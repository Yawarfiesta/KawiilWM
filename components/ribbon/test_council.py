"""Unit tests for The Council (config, skills, secrets, engine, adapters, archive, leaderboard)."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parent))

import council_config as cfg_mod
import council_engine as eng_mod


class _FakeHTTPResponse:
    def __init__(self, payload: dict) -> None:
        self._bytes = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._bytes

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *args) -> None:
        return None


class _FakeProcess:
    def __init__(
        self,
        *,
        stdout: str = "",
        stderr: str = "",
        returncode: int = 0,
        delay: float = 0.0,
        hang: bool = False,
    ) -> None:
        self._stdout = stdout
        self._stderr = stderr
        self._target_rc = returncode
        self._delay = delay
        self._hang = hang
        self.returncode: int | None = None
        self.terminated = False
        self.killed = False
        self.stdin = io.StringIO()
        self._start = time.monotonic()

    def poll(self) -> int | None:
        return self.returncode

    def communicate(self, timeout: float | None = None) -> tuple[str, str]:
        if self._hang:
            time.sleep(min(timeout or 0.05, 0.05))
            raise subprocess.TimeoutExpired(cmd=["fake"], timeout=timeout or 0.05)
        if self._delay:
            elapsed = time.monotonic() - self._start
            if elapsed < self._delay:
                step = min(timeout or self._delay, self._delay - elapsed)
                time.sleep(step)
                if time.monotonic() - self._start < self._delay:
                    raise subprocess.TimeoutExpired(cmd=["fake"], timeout=step)
        self.returncode = self._target_rc
        return self._stdout, self._stderr

    def terminate(self) -> None:
        self.terminated = True
        if not self._hang:
            self.returncode = -15

    def kill(self) -> None:
        self.killed = True
        self.returncode = -9

    def wait(self, timeout: float | None = None) -> int:
        if self.terminated and self._hang and not self.killed:
            raise subprocess.TimeoutExpired(cmd=["fake"], timeout=timeout or 0.01)
        if self.returncode is None:
            self.returncode = -9
        return self.returncode


class ConfigAndSkillsTests(unittest.TestCase):
    def test_first_run_seeds_9_default_seats_and_preserves_edits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "council" / "config.toml"
            cfg, err, created = cfg_mod.load_or_init_config(path)
            self.assertIsNone(err)
            self.assertTrue(created)
            self.assertTrue(path.is_file())
            self.assertEqual(len(cfg.seats), 9)
            self.assertEqual(
                [s.name for s in cfg.seats],
                [
                    "ChatGPT",
                    "Claude",
                    "Antigravity",
                    "DeepSeek R1",
                    "Gemini",
                    "DeepSeek",
                    "Grok",
                    "OpenCode",
                    "Factory Droid",
                ],
            )
            # Re-run preserves custom edits
            cfg.general.default_format = "Death match"
            cfg.seats[0].system_prompt = 'Line 1\n"Quoted" \\ path\tTab'
            cfg_mod.save_config(cfg, path)

            cfg2, err2, created2 = cfg_mod.load_or_init_config(path)
            self.assertIsNone(err2)
            self.assertFalse(created2)
            self.assertEqual(cfg2.general.default_format, "Death match")
            self.assertEqual(cfg2.seats[0].system_prompt, 'Line 1\n"Quoted" \\ path\tTab')
            # No leftover temp files
            self.assertEqual([p.name for p in path.parent.iterdir()], ["config.toml"])

    def test_malformed_toml_never_overwrites_file_and_reports_line_col(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.toml"
            broken = 'version = 1\n[general]\ndefault_format = "Cooperation"\nbad = [1, 2\n'
            path.write_text(broken, encoding="utf-8")

            fallback, err, created = cfg_mod.load_or_init_config(path)
            self.assertFalse(created)
            self.assertIsNotNone(err)
            assert err is not None
            self.assertTrue(err.is_toml_syntax)
            self.assertIsNotNone(err.line)
            self.assertIn("TOML syntax error", str(err))
            # Exact original file preserved untouched
            self.assertEqual(path.read_text(encoding="utf-8"), broken)
            self.assertEqual(len(fallback.seats), 9)

    def test_schema_validation_rejects_unknown_version_and_bad_seats(self) -> None:
        with self.assertRaises(cfg_mod.ConfigError):
            cfg_mod.parse_toml_text("version = 2\n")
        with self.assertRaises(cfg_mod.ConfigError):
            cfg_mod.parse_toml_text(
                'version = 1\n[[seats]]\nid = "Bad ID!"\nname = "X"\nkind = "manual"\n'
            )
        with self.assertRaises(cfg_mod.ConfigError):
            cfg_mod.parse_toml_text(
                'version = 1\n'
                '[[seats]]\nid = "dup"\nname = "A"\nkind = "manual"\n'
                '[[seats]]\nid = "dup"\nname = "B"\nkind = "manual"\n'
            )
        with self.assertRaises(cfg_mod.ConfigError):
            cfg_mod.parse_toml_text(
                'version = 1\n[general]\ntimeout_seconds = 5\n'
            )
        with self.assertRaises(cfg_mod.ConfigError):
            cfg_mod.parse_toml_text(
                'version = 1\n[[seats]]\nid = "c1"\nname = "CLI"\nkind = "cli"\ncommand = []\n'
            )

    def test_toml_roundtrip_all_seat_kinds(self) -> None:
        cfg = cfg_mod.default_config()
        cfg.seats[3].default_skills = ["arch-review", "red-team"]
        cfg.seats[4].base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
        cfg.seats[7].skill_delivery = "flag"
        rendered = cfg_mod.serialize_config(cfg)
        parsed = tomllib.loads(rendered)
        reloaded = cfg_mod.parse_config_dict(parsed)
        self.assertEqual(reloaded.seats[3].default_skills, ["arch-review", "red-team"])
        self.assertEqual(reloaded.seats[7].skill_delivery, "flag")
        self.assertEqual(len(reloaded.seats), 9)

    def test_skill_discovery_precedence_frontmatter_fallback_and_size_guardrail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root1 = Path(tmp) / "root1"
            root2 = Path(tmp) / "root2"
            (root1 / "arch").mkdir(parents=True)
            (root2 / "arch").mkdir(parents=True)
            (root1 / "arch" / "SKILL.md").write_text(
                '---\nname: "Architect Lens"\ndescription: "Focus on boundaries"\n---\n'
                "# Ignored Heading\nCheck module contracts.\n",
                encoding="utf-8",
            )
            (root2 / "arch" / "SKILL.md").write_text(
                "---\nname: Shadowed Arch\ndescription: Shadowed\n---\nOld body.\n",
                encoding="utf-8",
            )
            (root1 / "standalone.md").write_text(
                "# Red Team\n\nFind failure modes fast.\n\nMore details.\n",
                encoding="utf-8",
            )
            (root2 / "big.md").write_text(
                "# Huge Skill\n\n" + ("X" * 17000),
                encoding="utf-8",
            )

            catalog = cfg_mod.discover_skills([root1, root2])
            self.assertEqual(list(catalog.skills.keys()), ["arch", "standalone", "big"])
            # First-root precedence + duplicate warning
            self.assertEqual(catalog.skills["arch"].name, "Architect Lens")
            self.assertEqual(catalog.skills["arch"].description, "Focus on boundaries")
            self.assertNotIn("---", catalog.skills["arch"].body)
            self.assertIn("Check module contracts.", catalog.skills["arch"].body)
            self.assertEqual(len(catalog.warnings), 1)
            self.assertEqual(catalog.warnings[0].skill_id, "arch")
            self.assertEqual(catalog.warnings[0].kept_path, root1 / "arch" / "SKILL.md")
            self.assertEqual(catalog.warnings[0].shadowed_path, root2 / "arch" / "SKILL.md")

            # Heading/paragraph fallback
            self.assertEqual(catalog.skills["standalone"].name, "Red Team")
            self.assertEqual(
                catalog.skills["standalone"].description, "Find failure modes fast."
            )

            # Size guardrail > 16 KiB without truncation
            self.assertIsNone(catalog.oversized_warning(["arch", "standalone"]))
            warn = catalog.oversized_warning(["big"])
            self.assertIsNotNone(warn)
            assert warn is not None
            self.assertIn("Large skill payload:", warn)
            self.assertIn("KiB", warn)
            self.assertGreater(len(catalog.skills["big"].body), 17000)


class SecretResolutionTests(unittest.TestCase):
    def _api_seat(self) -> cfg_mod.SeatConfig:
        return cfg_mod.SeatConfig(
            id="gemini-free",
            name="Gemini",
            kind="api",
            provider="gemini",
            model="gemini-2.5-flash",
            api_key_env="GEMINI_API_KEY",
            api_key_keyring="kawiilwm/gemini",
        )

    def test_env_wins_over_keyring(self) -> None:
        called = []

        def fake_runner(*args, **kwargs):
            called.append(args)
            return subprocess.CompletedProcess(args[0], 0, "keyring-val", "")

        res = cfg_mod.resolve_api_key(
            self._api_seat(),
            env={"GEMINI_API_KEY": "  env-secret-123  "},
            runner=fake_runner,
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.source, "env")
        self.assertEqual(res.secret, "env-secret-123")
        self.assertEqual(called, [])
        self.assertNotIn("env-secret-123", repr(res))

    def test_keyring_fallback_when_env_missing(self) -> None:
        captured = {}

        def fake_runner(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["timeout"] = kwargs.get("timeout")
            return subprocess.CompletedProcess(cmd, 0, "keyring-secret-999\n", "")

        res = cfg_mod.resolve_api_key(self._api_seat(), env={}, runner=fake_runner)
        self.assertTrue(res.ok)
        self.assertEqual(res.source, "keyring")
        self.assertEqual(res.secret, "keyring-secret-999")
        self.assertEqual(
            captured["cmd"],
            ["secret-tool", "lookup", "service", "kawiilwm-council", "key", "kawiilwm/gemini"],
        )
        self.assertEqual(captured["timeout"], 3)
        self.assertNotIn("keyring-secret-999", repr(res))

    def test_missing_key_returns_setup_hints(self) -> None:
        def failing_runner(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 1, "", "not found")

        res = cfg_mod.resolve_api_key(self._api_seat(), env={}, runner=failing_runner)
        self.assertFalse(res.ok)
        self.assertIsNone(res.secret)
        hints_joined = "\n".join(res.setup_hints)
        self.assertIn('export GEMINI_API_KEY="..."', hints_joined)
        self.assertIn(
            'secret-tool store --label="KawiilWM Council (Gemini)" service kawiilwm-council key kawiilwm/gemini',
            hints_joined,
        )


class EngineBlindAndRoundGateTests(unittest.TestCase):
    def _sample_seats(self) -> list[cfg_mod.SeatConfig]:
        return [
            cfg_mod.SeatConfig(
                id="deepseek-r1-local",
                name="DeepSeek R1",
                kind="ollama",
                model="deepseek-r1:latest",
                endpoint="http://127.0.0.1:11434",
            ),
            cfg_mod.SeatConfig(
                id="gemini-free",
                name="Gemini",
                kind="api",
                provider="gemini",
                model="gemini-2.5-flash",
                api_key_env="GEMINI_API_KEY",
            ),
            cfg_mod.SeatConfig(
                id="claude-web",
                name="Claude",
                kind="manual",
            ),
            cfg_mod.SeatConfig(
                id="opencode-cli",
                name="OpenCode",
                kind="cli",
                command=["opencode", "run", "{prompt}"],
                workspace_mode="readonly",
                skill_delivery="prompt",
            ),
        ]

    def test_prestart_validation_gate(self) -> None:
        seats = self._sample_seats()
        with tempfile.TemporaryDirectory() as ws:
            # Empty brief
            v = eng_mod.validate_session_start(
                "Cooperation", "   ", [(seats[0], None), (seats[2], None)], ws
            )
            self.assertFalse(v.ok)

            # Death match needs exactly 2
            v = eng_mod.validate_session_start(
                "Death match", "Brief", [(seats[0], None)], ws
            )
            self.assertFalse(v.ok)

            # Team competition needs both teams
            v = eng_mod.validate_session_start(
                "Team competition", "Brief", [(seats[0], "Team A"), (seats[2], "Team A")], ws
            )
            self.assertFalse(v.ok)

            # Missing API key caught in preflight
            v = eng_mod.validate_session_start(
                "Cooperation",
                "Brief",
                [(seats[0], None), (seats[1], None)],
                ws,
                env={},
                secret_resolver=lambda s, env=None: cfg_mod.SecretResolution(
                    ok=False, error="Missing key", setup_hints=("export GEMINI_API_KEY=...",)
                ),
            )
            self.assertFalse(v.ok)
            self.assertIn("gemini-free", v.missing_keys)

            # Bad CLI workspace path blocked
            v = eng_mod.validate_session_start(
                "Cooperation",
                "Brief",
                [(seats[0], None), (seats[3], None)],
                "/nonexistent/path/for/council/test",
            )
            self.assertFalse(v.ok)

            # Valid lineup passes
            v = eng_mod.validate_session_start(
                "Cooperation",
                "Brief",
                [(seats[0], None), (seats[3], None)],
                ws,
            )
            self.assertTrue(v.ok)

    def test_blind_prompt_leak_prevention_across_all_formats(self) -> None:
        seats = self._sample_seats()
        forbidden = [
            "deepseek-r1-local",
            "DeepSeek R1",
            "deepseek-r1:latest",
            "gemini-free",
            "Gemini",
            "gemini-2.5-flash",
            "claude-web",
            "Claude",
            "opencode-cli",
            "OpenCode",
        ]

        # 1. Cooperation R2 & R3
        session = eng_mod.create_session(
            format_name="Cooperation",
            brief="Design a reliable event loop.",
            selected_seats=[(seats[0], None), (seats[1], None), (seats[2], None)],
            general=cfg_mod.GeneralConfig(blind_review=True),
            skill_catalog=cfg_mod.SkillCatalog(),
            rng=random.Random(42),
        )
        r1 = eng_mod.prepare_round(session, 1)
        for alias in r1.entries:
            r1.entries[alias].response = f"Proposal from {alias}"
            r1.entries[alias].status = "done"

        r2 = eng_mod.prepare_round(session, 2)
        for entry in r2.entries.values():
            self.assertIn("[Blind Review Rules]", entry.prompt)
            for secret_id in forbidden:
                self.assertNotIn(secret_id, entry.prompt)
            entry.response = f"Critique from {entry.alias}"
            entry.status = "done"

        r3 = eng_mod.prepare_round(session, 3)
        self.assertEqual(len(r3.entries), 1)
        chair_prompt = next(iter(r3.entries.values())).prompt
        self.assertIn("[Blind Review Rules]", chair_prompt)
        for secret_id in forbidden:
            self.assertNotIn(secret_id, chair_prompt)

        # 2. Team competition R2 & R3
        t_session = eng_mod.create_session(
            format_name="Team competition",
            brief="Compare Wayland protocols.",
            selected_seats=[
                (seats[0], "Team A"),
                (seats[1], "Team A"),
                (seats[2], "Team B"),
                (seats[3], "Team B"),
            ],
            general=cfg_mod.GeneralConfig(blind_review=True),
            skill_catalog=cfg_mod.SkillCatalog(),
            rng=random.Random(7),
        )
        tr1 = eng_mod.prepare_round(t_session, 1)
        for alias in tr1.entries:
            tr1.entries[alias].response = f"Team pitch {alias}"
            tr1.entries[alias].status = "done"
        tr2 = eng_mod.prepare_round(t_session, 2)
        for entry in tr2.entries.values():
            self.assertIn("[Blind Review Rules]", entry.prompt)
            for secret_id in forbidden:
                self.assertNotIn(secret_id, entry.prompt)
            entry.response = f"Cross critique {entry.alias}"
            entry.status = "done"
        tr3 = eng_mod.prepare_round(t_session, 3)
        for entry in tr3.entries.values():
            for secret_id in forbidden:
                self.assertNotIn(secret_id, entry.prompt)

        # 3. Death match R2
        d_session = eng_mod.create_session(
            format_name="Death match",
            brief="SQLite vs JSON archives.",
            selected_seats=[(seats[0], None), (seats[2], None)],
            general=cfg_mod.GeneralConfig(blind_review=True),
            skill_catalog=cfg_mod.SkillCatalog(),
            rng=random.Random(99),
        )
        dr1 = eng_mod.prepare_round(d_session, 1)
        for alias in dr1.entries:
            dr1.entries[alias].response = f"Opening {alias}"
            dr1.entries[alias].status = "done"
        dr2 = eng_mod.prepare_round(d_session, 2)
        for entry in dr2.entries.values():
            self.assertIn("[Opponent's Round 1 Opening]", entry.prompt)
            for secret_id in forbidden:
                self.assertNotIn(secret_id, entry.prompt)

    def test_round_gates_degraded_completion_and_immutability(self) -> None:
        seats = self._sample_seats()
        # Cooperation: 2 of 3 done -> degraded advance allowed; 1 of 3 -> fallback_verdict
        coop = eng_mod.create_session(
            format_name="Cooperation",
            brief="Test gates.",
            selected_seats=[(seats[0], None), (seats[2], None), (seats[3], None)],
            general=cfg_mod.GeneralConfig(),
            skill_catalog=cfg_mod.SkillCatalog(),
            rng=random.Random(1),
        )
        r1 = eng_mod.prepare_round(coop, 1)
        aliases = list(r1.entries.keys())
        r1.entries[aliases[0]].status = "done"
        r1.entries[aliases[0]].response = "R1 A"
        eng_mod.skip_seat_in_round(coop, aliases[1])
        r1.entries[aliases[2]].status = "error"
        gate = eng_mod.evaluate_round_gate(coop)
        self.assertEqual(gate.next_action, "fallback_verdict")
        self.assertFalse(gate.can_advance)

        # Retry & complete second seat -> degraded advance to R2 allowed
        eng_mod.reset_seat_for_retry(coop, aliases[2])
        r1.entries[aliases[2]].status = "done"
        r1.entries[aliases[2]].response = "R1 C"
        gate = eng_mod.evaluate_round_gate(coop)
        self.assertEqual(gate.next_action, "next_round")
        self.assertTrue(gate.degraded)

        # Advancing freezes R1
        eng_mod.prepare_round(coop, 2)
        self.assertTrue(r1.frozen)
        # Try mutating R1 directly via frozen check on current round
        r2 = coop.current_round()
        assert r2 is not None
        r2.frozen = True
        with self.assertRaises(RuntimeError):
            eng_mod.submit_manual_response(coop, aliases[0], "late")

        # Death match: 1 failed R1 -> cannot run R2
        dm = eng_mod.create_session(
            format_name="Death match",
            brief="Duel.",
            selected_seats=[(seats[0], None), (seats[2], None)],
            general=cfg_mod.GeneralConfig(),
            skill_catalog=cfg_mod.SkillCatalog(),
            rng=random.Random(2),
        )
        dr1 = eng_mod.prepare_round(dm, 1)
        d_aliases = list(dr1.entries.keys())
        dr1.entries[d_aliases[0]].status = "done"
        dr1.entries[d_aliases[0]].response = "Opening 1"
        dr1.entries[d_aliases[1]].status = "error"
        self.assertEqual(eng_mod.evaluate_round_gate(dm).next_action, "fallback_verdict")

        dr1.entries[d_aliases[1]].status = "done"
        dr1.entries[d_aliases[1]].response = "Opening 2"
        self.assertEqual(eng_mod.evaluate_round_gate(dm).next_action, "next_round")
        dr2 = eng_mod.prepare_round(dm, 2)
        dr2.entries[d_aliases[0]].status = "done"
        dr2.entries[d_aliases[0]].response = "Rebuttal 1"
        eng_mod.skip_seat_in_round(dm, d_aliases[1])
        self.assertEqual(eng_mod.evaluate_round_gate(dm).next_action, "verdict")

        # Team competition: requires >= 1 per team for R1 -> R2
        tc = eng_mod.create_session(
            format_name="Team competition",
            brief="Teams.",
            selected_seats=[(seats[0], "Team A"), (seats[2], "Team B")],
            general=cfg_mod.GeneralConfig(),
            skill_catalog=cfg_mod.SkillCatalog(),
            rng=random.Random(3),
        )
        tr1 = eng_mod.prepare_round(tc, 1)
        t_aliases = list(tr1.entries.keys())
        tr1.entries[t_aliases[0]].status = "done"
        tr1.entries[t_aliases[0]].response = "A"
        eng_mod.skip_seat_in_round(tc, t_aliases[1])
        self.assertEqual(eng_mod.evaluate_round_gate(tc).next_action, "fallback_verdict")


class TransportAdapterAndRunnerTests(unittest.TestCase):
    def test_ollama_and_api_adapters_and_error_redaction(self) -> None:
        calls: list[tuple[str, dict, dict]] = []

        def fake_opener(req: urllib.request.Request, timeout: float = 10):
            url = req.full_url
            headers = {k.lower(): v for k, v in req.header_items()}
            body = json.loads(req.data.decode("utf-8"))
            calls.append((url, headers, body))
            if url.endswith("/api/chat"):
                return _FakeHTTPResponse({"message": {"content": "Ollama reply"}})
            if ":generateContent" in url:
                return _FakeHTTPResponse(
                    {"candidates": [{"content": {"parts": [{"text": "Gemini native"}]}}]}
                )
            if url.endswith("/chat/completions"):
                return _FakeHTTPResponse(
                    {"choices": [{"message": {"content": "OpenAI compat reply"}}]}
                )
            if url.endswith("/v1/messages"):
                return _FakeHTTPResponse(
                    {"content": [{"type": "text", "text": "Anthropic reply"}]}
                )
            raise AssertionError(f"Unexpected URL {url}")

        # Ollama
        ollama_seat = cfg_mod.SeatConfig(
            id="ol", name="Ollama", kind="ollama", model="deepseek-r1:latest"
        )
        self.assertEqual(
            eng_mod.call_ollama(ollama_seat, "hi", 10, opener=fake_opener),
            "Ollama reply",
        )

        # Gemini native
        gem_native = cfg_mod.SeatConfig(
            id="gn",
            name="Gemini",
            kind="api",
            provider="gemini",
            model="gemini-2.5-flash",
            api_key_env="GEMINI_API_KEY",
        )
        self.assertEqual(
            eng_mod.call_api(
                gem_native, "hi", 10, env={"GEMINI_API_KEY": "secret-g"}, opener=fake_opener
            ),
            "Gemini native",
        )
        self.assertEqual(calls[-1][1]["x-goog-api-key"], "secret-g")

        # Gemini OpenAI-compatible endpoint
        gem_oai = cfg_mod.SeatConfig(
            id="go",
            name="Gemini OAI",
            kind="api",
            provider="gemini",
            model="gemini-2.5-flash",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
            api_key_env="GEMINI_API_KEY",
        )
        self.assertEqual(
            eng_mod.call_api(
                gem_oai, "hi", 10, env={"GEMINI_API_KEY": "secret-go"}, opener=fake_opener
            ),
            "OpenAI compat reply",
        )
        self.assertEqual(calls[-1][1]["authorization"], "Bearer secret-go")

        # OpenAI compat
        oai_seat = cfg_mod.SeatConfig(
            id="ds",
            name="DeepSeek",
            kind="api",
            provider="openai_compat",
            model="deepseek-chat",
            base_url="https://api.deepseek.com/v1",
            api_key_env="DEEPSEEK_API_KEY",
        )
        self.assertEqual(
            eng_mod.call_api(
                oai_seat, "hi", 10, env={"DEEPSEEK_API_KEY": "secret-ds"}, opener=fake_opener
            ),
            "OpenAI compat reply",
        )

        # Anthropic
        anth_seat = cfg_mod.SeatConfig(
            id="cl",
            name="Claude API",
            kind="api",
            provider="anthropic",
            model="claude-sonnet",
            api_key_env="ANTHROPIC_API_KEY",
        )
        self.assertEqual(
            eng_mod.call_api(
                anth_seat, "hi", 10, env={"ANTHROPIC_API_KEY": "secret-an"}, opener=fake_opener
            ),
            "Anthropic reply",
        )
        self.assertEqual(calls[-1][1]["x-api-key"], "secret-an")

        # HTTP 401/429 & timeout error handling with secret redaction
        def error_opener(code: int, leaked_body: str):
            def _open(req, timeout=10):
                raise urllib.error.HTTPError(
                    req.full_url,
                    code,
                    "Error",
                    {},
                    io.BytesIO(leaked_body.encode("utf-8")),
                )

            return _open

        with self.assertRaises(eng_mod.TransportError) as ctx401:
            eng_mod.call_api(
                oai_seat,
                "hi",
                10,
                env={"DEEPSEEK_API_KEY": "super-secret-token"},
                opener=error_opener(401, "Invalid key super-secret-token"),
            )
        self.assertIn("401", str(ctx401.exception))
        self.assertNotIn("super-secret-token", str(ctx401.exception))

        with self.assertRaises(eng_mod.TransportError) as ctx429:
            eng_mod.call_api(
                oai_seat,
                "hi",
                10,
                env={"DEEPSEEK_API_KEY": "tok"},
                opener=error_opener(429, "Rate limit exceeded"),
            )
        self.assertIn("429", str(ctx429.exception))

        def timeout_opener(req, timeout=10):
            raise TimeoutError("timed out")

        with self.assertRaises(eng_mod.TransportError) as ctx_to:
            eng_mod.call_api(
                oai_seat, "hi", 10, env={"DEEPSEEK_API_KEY": "tok"}, opener=timeout_opener
            )
        self.assertIn("timed out", str(ctx_to.exception))

    def test_cli_readonly_flags_stdin_timeout_and_write_enabled_apply(self) -> None:
        skill = cfg_mod.Skill(
            id="review",
            name="Review",
            description="Desc",
            body="Check bugs.",
            path=Path("/tmp/skills/review/SKILL.md"),
            root=Path("/tmp/skills"),
            size_bytes=11,
        )
        droid_seat = cfg_mod.SeatConfig(
            id="factory-droid-cli",
            name="Factory Droid",
            kind="cli",
            command=["droid", "exec", "{prompt}"],
            workspace_mode="readonly",
            skill_delivery="flag",
        )
        # Read-only round invocation has --skill flag and NO --auto
        argv_ro, stdin_ro = eng_mod.build_cli_invocation(
            droid_seat, "PROMPT", [skill], write_enabled=False
        )
        self.assertIsNone(stdin_ro)
        self.assertNotIn("--auto", argv_ro)
        self.assertEqual(
            argv_ro, ["droid", "exec", "--skill", "/tmp/skills/review/SKILL.md", "PROMPT"]
        )

        # Write-enabled apply invocation adds --auto medium
        argv_rw, _ = eng_mod.build_cli_invocation(
            droid_seat, "PROMPT", [skill], write_enabled=True
        )
        self.assertIn("--auto", argv_rw)

        # Without {prompt}, prompt passes via stdin
        stdin_seat = cfg_mod.SeatConfig(
            id="stdin-cli", name="StdinCLI", kind="cli", command=["tool", "run"]
        )
        argv_st, stdin_txt = eng_mod.build_cli_invocation(stdin_seat, "HELLO", [])
        self.assertEqual(argv_st, ["tool", "run"])
        self.assertEqual(stdin_txt, "HELLO")

        # Timeout terminates & kills hung process
        hung = _FakeProcess(hang=True)
        with tempfile.TemporaryDirectory() as ws:
            with self.assertRaises(eng_mod.TransportError) as ctx:
                eng_mod.call_cli(
                    droid_seat,
                    "PROMPT",
                    0.15,
                    workspace_path=ws,
                    popen_factory=lambda *a, **kw: hung,
                )
            self.assertIn("timed out", str(ctx.exception))
            self.assertTrue(hung.terminated)
            self.assertTrue(hung.killed)

    def test_concurrent_round_runner_and_post_verdict_apply(self) -> None:
        ollama_seat = cfg_mod.SeatConfig(
            id="ol", name="DeepSeek R1", kind="ollama", model="deepseek-r1:latest"
        )
        cli_seat = cfg_mod.SeatConfig(
            id="opencode-cli",
            name="OpenCode",
            kind="cli",
            command=["opencode", "run", "{prompt}"],
            workspace_mode="readonly",
        )
        manual_seat = cfg_mod.SeatConfig(id="claude-web", name="Claude", kind="manual")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            arch_dir = Path(tmp) / "sessions"
            session = eng_mod.create_session(
                format_name="Cooperation",
                brief="Improve focus management.",
                selected_seats=[
                    (ollama_seat, None),
                    (cli_seat, None),
                    (manual_seat, None),
                ],
                general=cfg_mod.GeneralConfig(blind_review=True),
                skill_catalog=cfg_mod.SkillCatalog(),
                workspace_path=str(ws),
                rng=random.Random(5),
            )
            eng_mod.prepare_round(session, 1)

            updates: list[tuple[int, str]] = []
            runner = eng_mod.RoundRunner(
                opener=lambda req, timeout=10: _FakeHTTPResponse(
                    {"message": {"content": "Ollama R1 output"}}
                ),
                popen_factory=lambda *a, **kw: _FakeProcess(
                    stdout="OpenCode R1 output", returncode=0
                ),
            )
            try:
                futures = runner.start_round_workers(
                    session, lambda r, a: updates.append((r, a))
                )
                for f in futures:
                    f.result(timeout=5)

                r1 = session.current_round()
                assert r1 is not None
                # Manual seat stays awaiting_manual; automated seats are done
                statuses = {
                    session.participant_by_alias(a).seat.kind: e.status
                    for a, e in r1.entries.items()
                }
                self.assertEqual(statuses["ollama"], "done")
                self.assertEqual(statuses["cli"], "done")
                self.assertEqual(statuses["manual"], "awaiting_manual")

                # Submit manual response -> gate opens
                manual_alias = next(
                    a
                    for a in r1.entries
                    if session.participant_by_alias(a).seat.kind == "manual"
                )
                eng_mod.submit_manual_response(session, manual_alias, "Manual R1 output")
                self.assertTrue(eng_mod.evaluate_round_gate(session).all_done)

                # Cast verdict, archive, then run Milestone 4 post-verdict apply
                cli_alias = next(
                    p.alias for p in session.participants if p.seat.id == "opencode-cli"
                )
                eng_mod.cast_verdict(
                    session,
                    kind="winner_seat",
                    winner_aliases=[cli_alias],
                    notes="Apply minimal patch.",
                )
                jp, mp = eng_mod.save_session_archive(session, archive_dir=arch_dir)
                self.assertTrue(jp.is_file() and mp.is_file())

                apply_fut = runner.run_post_verdict_apply(
                    session, cli_seat, "Accepted solution body"
                )
                rec = apply_fut.result(timeout=5)
                self.assertTrue(rec.triggered)
                self.assertEqual(rec.seat_id, "opencode-cli")
                self.assertEqual(rec.exit_code, 0)

                jp2, mp2 = eng_mod.save_session_archive(session, archive_dir=arch_dir)
                self.assertEqual(jp2, jp)
                saved = json.loads(jp2.read_text(encoding="utf-8"))
                self.assertTrue(saved["post_verdict_apply"]["triggered"])
                self.assertEqual(saved["post_verdict_apply"]["exit_code"], 0)
                self.assertIn("## Post-Verdict Apply", mp2.read_text(encoding="utf-8"))
            finally:
                runner.shutdown()


class ArchiveAndLeaderboardTests(unittest.TestCase):
    def _make_archive_record(
        self,
        *,
        session_id: str,
        fmt: str = "Cooperation",
        blind: bool = True,
        verdict_kind: str = "winner_seat",
        winner_aliases: list[str] | None = None,
        winner_team: str | None = None,
        skills_a: list[str] | None = None,
        skills_b: list[str] | None = None,
        r1_b_status: str = "done",
    ) -> dict:
        return {
            "schema_version": 1,
            "session_id": session_id,
            "created_at": "2026-12-14T22:55:00+01:00",
            "completed_at": "2026-12-14T23:00:00+01:00",
            "format": fmt,
            "blind_review": blind,
            "brief": "Test brief",
            "workspace_path": "/tmp",
            "participants": [
                {
                    "alias": "Seat 1",
                    "team": "Team A" if fmt == "Team competition" else None,
                    "seat_id": "seat-a",
                    "seat_name": "Seat Alpha",
                    "kind": "ollama",
                    "model": "model-a",
                    "provider": None,
                    "active_skills": skills_a if skills_a is not None else ["s1"],
                },
                {
                    "alias": "Seat 2",
                    "team": "Team B" if fmt == "Team competition" else None,
                    "seat_id": "seat-b",
                    "seat_name": "Seat Beta",
                    "kind": "api",
                    "model": "model-b",
                    "provider": "gemini",
                    "active_skills": skills_b if skills_b is not None else [],
                },
            ],
            "rounds": [
                {
                    "round_index": 1,
                    "stage_name": "Independent proposals",
                    "started_at": "2026-12-14T22:55:00+01:00",
                    "completed_at": "2026-12-14T22:56:00+01:00",
                    "entries": [
                        {
                            "alias": "Seat 1",
                            "status": "done",
                            "prompt_sha256": "aaa",
                            "response": "Ans 1",
                            "error": None,
                            "duration_ms": 100,
                            "skipped": False,
                        },
                        {
                            "alias": "Seat 2",
                            "status": r1_b_status,
                            "prompt_sha256": "bbb",
                            "response": "Ans 2" if r1_b_status == "done" else "",
                            "error": None,
                            "duration_ms": 100,
                            "skipped": r1_b_status == "skipped",
                        },
                    ],
                }
            ],
            "verdict": {
                "kind": verdict_kind,
                "winner_aliases": winner_aliases or [],
                "winner_team": winner_team,
                "notes": "Note",
                "revealed_at": "2026-12-14T23:00:00+01:00",
            },
            "post_verdict_apply": {
                "triggered": False,
                "seat_id": None,
                "command": None,
                "exit_code": None,
            },
        }

    def test_archive_collision_and_xdg_data_home(self) -> None:
        seat1 = cfg_mod.SeatConfig(id="s1", name="One", kind="manual")
        seat2 = cfg_mod.SeatConfig(id="s2", name="Two", kind="manual")
        with tempfile.TemporaryDirectory() as tmp:
            old_xdg = os.environ.get("XDG_DATA_HOME")
            os.environ["XDG_DATA_HOME"] = tmp
            try:
                general = cfg_mod.GeneralConfig()
                resolved = cfg_mod.resolve_archive_dir(general)
                self.assertEqual(
                    resolved, Path(tmp) / "kawiilwm" / "council" / "sessions"
                )

                s_a = eng_mod.create_session(
                    format_name="Cooperation",
                    brief="Same title",
                    selected_seats=[(seat1, None), (seat2, None)],
                    general=general,
                    skill_catalog=cfg_mod.SkillCatalog(),
                )
                s_a.session_id = "20261214-225500-same-title"
                eng_mod.cast_verdict(s_a, kind="consensus", notes="All agreed.")
                jp1, mp1 = eng_mod.save_session_archive(s_a)

                s_b = eng_mod.create_session(
                    format_name="Cooperation",
                    brief="Same title",
                    selected_seats=[(seat1, None), (seat2, None)],
                    general=general,
                    skill_catalog=cfg_mod.SkillCatalog(),
                )
                s_b.session_id = "20261214-225500-same-title"
                eng_mod.cast_verdict(s_b, kind="consensus")
                jp2, mp2 = eng_mod.save_session_archive(s_b)

                self.assertEqual(jp1.name, "20261214-225500-same-title.json")
                self.assertEqual(jp2.name, "20261214-225500-same-title-2.json")
                self.assertTrue(mp1.is_file() and mp2.is_file())
                md_text = mp1.read_text(encoding="utf-8")
                self.assertIn("## Shared brief", md_text)
                self.assertIn("## Participants (Post-Reveal)", md_text)
                self.assertIn("## Verdict & Notes", md_text)
            finally:
                if old_xdg is None:
                    os.environ.pop("XDG_DATA_HOME", None)
                else:
                    os.environ["XDG_DATA_HOME"] = old_xdg

    def test_leaderboard_math_grouping_exclusions_and_corrupt_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            records = [
                # 3 blind wins for Seat 1
                self._make_archive_record(session_id="s1", winner_aliases=["Seat 1"]),
                self._make_archive_record(session_id="s2", winner_aliases=["Seat 1"]),
                self._make_archive_record(session_id="s3", winner_aliases=["Seat 1"]),
                # 1 blind tie (0.5 each)
                self._make_archive_record(
                    session_id="s4",
                    verdict_kind="tie",
                    winner_aliases=["Seat 1", "Seat 2"],
                ),
                # 1 blind team win for Team B (Seat 2)
                self._make_archive_record(
                    session_id="s5",
                    fmt="Team competition",
                    verdict_kind="winner_team",
                    winner_team="Team B",
                ),
                # Consensus (separate count, NOT in win-rate denominator)
                self._make_archive_record(session_id="s6", verdict_kind="consensus"),
                # Aborted (excluded)
                self._make_archive_record(session_id="s7", verdict_kind="aborted"),
                # Non-blind (excluded)
                self._make_archive_record(
                    session_id="s8", blind=False, winner_aliases=["Seat 2"]
                ),
            ]
            for rec in records:
                (d / f"{rec['session_id']}.json").write_text(
                    json.dumps(rec), encoding="utf-8"
                )
            # Corrupt & wrong-schema files
            (d / "corrupt1.json").write_text("{not valid json", encoding="utf-8")
            (d / "corrupt2.json").write_text(
                json.dumps({"schema_version": 99}), encoding="utf-8"
            )

            report = eng_mod.aggregate_leaderboard(d, group_by="seat_model")
            self.assertEqual(report.corrupt_files, 2)
            self.assertEqual(report.total_sessions, 8)
            self.assertEqual(report.eligible_blind_sessions, 5)
            self.assertEqual(report.consensus_sessions, 1)
            self.assertEqual(report.excluded_sessions, 2)

            by_key = {r.key: r for r in report.rows}
            row_a = by_key["seat-a::model-a"]
            row_b = by_key["seat-b::model-b"]
            # Seat A: 3 wins, 1 tie, 1 loss over 5 eligible -> (3 + 0.5)/5 = 0.70, not low_sample
            self.assertEqual((row_a.wins, row_a.ties, row_a.losses), (3, 1, 1))
            self.assertAlmostEqual(row_a.win_rate, 0.7)
            self.assertFalse(row_a.low_sample)
            self.assertEqual(row_a.consensus_count, 1)
            # Seat B: 1 win, 1 tie, 3 losses over 5 eligible -> (1 + 0.5)/5 = 0.30
            self.assertEqual((row_b.wins, row_b.ties, row_b.losses), (1, 1, 3))
            self.assertAlmostEqual(row_b.win_rate, 0.3)

            # Group by skill_set
            skill_report = eng_mod.aggregate_leaderboard(d, group_by="skill_set")
            skill_keys = {r.key for r in skill_report.rows}
            self.assertEqual(skill_keys, {"s1", "(none)"})

            # Group by format with format filter -> Team competition has 1 session (<5 -> low_sample)
            fmt_report = eng_mod.aggregate_leaderboard(
                d, group_by="format", format_filter="Team competition"
            )
            self.assertEqual(len(fmt_report.rows), 1)
            self.assertEqual(fmt_report.rows[0].key, "Team competition")
            self.assertTrue(fmt_report.rows[0].low_sample)

    def test_leaderboard_excludes_participants_who_skipped_round_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            rec = self._make_archive_record(
                session_id="r1-skip",
                winner_aliases=["Seat 1"],
                r1_b_status="skipped",
            )
            (d / "r1-skip.json").write_text(json.dumps(rec), encoding="utf-8")
            report = eng_mod.aggregate_leaderboard(d, group_by="seat_model")
            keys = {r.key for r in report.rows}
            self.assertIn("seat-a::model-a", keys)
            self.assertNotIn("seat-b::model-b", keys)


class PromptTemplateAndIntegrationTests(unittest.TestCase):
    def test_verbatim_prompt_sections_optional_blocks_and_skill_delivery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "skills"
            (root / "arch").mkdir(parents=True)
            (root / "arch" / "SKILL.md").write_text(
                "---\nname: Architect\ndescription: Boundary review\n---\nKeep modules small.\n",
                encoding="utf-8",
            )
            catalog = cfg_mod.discover_skills([root])

            cli_prompt_seat = cfg_mod.SeatConfig(
                id="cli-p",
                name="CLI Prompt",
                kind="cli",
                command=["opencode", "run", "{prompt}"],
                workspace_mode="readonly",
                skill_delivery="prompt",
                default_skills=["arch"],
                system_prompt="Be concise.",
            )
            cli_flag_seat = cfg_mod.SeatConfig(
                id="cli-f",
                name="CLI Flag",
                kind="cli",
                command=["droid", "exec", "{prompt}"],
                workspace_mode="none",
                skill_delivery="flag",
                default_skills=["arch"],
                system_prompt="",
            )

            session = eng_mod.create_session(
                format_name="Cooperation",
                brief="Refactor IPC layer.",
                selected_seats=[(cli_prompt_seat, None), (cli_flag_seat, None)],
                general=cfg_mod.GeneralConfig(blind_review=False),
                skill_catalog=catalog,
                workspace_path=tmp,
            )
            r1 = eng_mod.prepare_round(session, 1)
            p_prompt = next(
                r1.entries[p.alias].prompt
                for p in session.participants
                if p.seat.id == "cli-p"
            )
            f_prompt = next(
                r1.entries[p.alias].prompt
                for p in session.participants
                if p.seat.id == "cli-f"
            )

            # Prompt-delivered seat gets Seat Mandate, Active Skills, Workspace Grounding, and R1 structure
            self.assertIn("[Seat Mandate]\nBe concise.", p_prompt)
            self.assertIn("[Active Skills]", p_prompt)
            self.assertIn("### Skill: Architect (arch)\nKeep modules small.", p_prompt)
            self.assertIn("[Workspace Grounding — Read-Only]", p_prompt)
            self.assertIn("## Recommendation", p_prompt)
            self.assertNotIn("[Blind Review Rules]", p_prompt)

            # Flag-delivered seat with workspace_mode="none" and empty system_prompt omits all 3 optional blocks cleanly
            self.assertNotIn("[Seat Mandate]", f_prompt)
            self.assertNotIn("[Active Skills]", f_prompt)
            self.assertNotIn("[Workspace Grounding — Read-Only]", f_prompt)
            self.assertTrue(
                f_prompt.startswith(
                    "[Council Session · Cooperation · Round 1: Independent Proposal]"
                )
            )

            # Post-verdict handoff prompt contract
            eng_mod.cast_verdict(session, kind="consensus", notes="Keep diff small.")
            apply_prompt = eng_mod.build_post_verdict_apply_prompt(
                session, cli_prompt_seat, "Use Unix domain socket."
            )
            self.assertIn("[Council Post-Verdict Implementation Handoff]", apply_prompt)
            self.assertIn("[Accepted Solution]\nUse Unix domain socket.", apply_prompt)
            self.assertIn("[User Verdict Notes]\nKeep diff small.", apply_prompt)
            self.assertIn("[Execution Rules]", apply_prompt)

    def test_shell_exports_compatible(self) -> None:
        import council

        self.assertTrue(hasattr(council, "Council"))
        self.assertTrue(hasattr(council, "choice"))
        self.assertEqual(len(council.SEATS), 9)


class ThemeTests(unittest.TestCase):
    def _prompts_for_theme(self, theme: str) -> list[str]:
        seats = [s for s in cfg_mod.default_seats() if s.kind in ("ollama", "api")][:3]
        session = eng_mod.create_session(
            format_name="Cooperation",
            brief="Design a reliable event loop.",
            selected_seats=[(seat, None) for seat in seats],
            general=cfg_mod.GeneralConfig(blind_review=True, theme=theme),
            skill_catalog=cfg_mod.SkillCatalog(),
            rng=random.Random(7),
        )
        r1 = eng_mod.prepare_round(session, 1)
        prompts = [r1.entries[a].prompt for a in sorted(r1.entries)]
        for entry in r1.entries.values():
            entry.response = f"Proposal from {entry.alias}"
            entry.status = "done"
        r2 = eng_mod.prepare_round(session, 2)
        prompts.extend(r2.entries[a].prompt for a in sorted(r2.entries))
        return prompts

    def test_theme_never_changes_prompts(self) -> None:
        living = self._prompts_for_theme("living")
        dead = self._prompts_for_theme("dead")
        self.assertEqual(
            [eng_mod.prompt_sha256(p) for p in living],
            [eng_mod.prompt_sha256(p) for p in dead],
        )
        for prompt in dead:
            self.assertNotIn("Ancestor", prompt)
            self.assertNotIn("Xibalba", prompt)

    def test_theme_config_round_trip_default_and_validation(self) -> None:
        cfg = cfg_mod.default_config()
        self.assertEqual(cfg.general.theme, "living")
        cfg.general.theme = "dead"
        text = cfg_mod.serialize_config(cfg)
        self.assertIn('theme = "dead"', text)
        self.assertEqual(cfg_mod.parse_toml_text(text).general.theme, "dead")
        # Older configs without the key load as the living theme.
        legacy = text.replace('theme = "dead"\n', "")
        self.assertEqual(cfg_mod.parse_toml_text(legacy).general.theme, "living")
        with self.assertRaises(cfg_mod.ConfigError):
            cfg_mod.parse_toml_text(text.replace('theme = "dead"', 'theme = "zombie"'))

    def test_theme_strings_and_aliases(self) -> None:
        import council_theme as th

        self.assertEqual(set(th.STRINGS["living"]), set(th.STRINGS["dead"]))
        self.assertEqual(th.text("living", "advance", n=2, house="Razor House"), "Advance to Round 2")
        self.assertEqual(th.text("dead", "advance", n=2, house="Razor House"), "Pass on to the Razor House")
        self.assertEqual(th.text("bogus", "start"), "Start session")
        self.assertEqual(th.house_for("Death match", 2), "Bat House")
        self.assertEqual(th.display_alias("dead", "Team A · Seat 2"), "Team A · Ancestor 2")
        self.assertEqual(th.display_alias("living", "Seat 2"), "Seat 2")

    def test_day_sign_depends_only_on_position_and_date(self) -> None:
        import council_theme as th
        from datetime import date

        day = date(2012, 12, 21)
        self.assertEqual(th.day_sign_for(1, day), "4 Ajaw")
        self.assertEqual(th.day_sign_for(2, day), "5 Imix’")
        with self.assertRaises(ValueError):
            th.day_sign_for(0, day)


class FolioCalendarHeaderTests(unittest.TestCase):
    def test_folio_header_shows_gregorian_and_maya_dates(self) -> None:
        md = eng_mod.render_session_markdown(
            {
                "session_id": "20121221-120000-baktun",
                "created_at": "2012-12-21T12:00:00+01:00",
                "completed_at": "2012-12-22T00:10:00+01:00",
                "participants": [],
                "rounds": [],
            }
        )
        self.assertIn(
            "- **Convened (Gregorian):** Friday 21 December 2012 · 12:00 (UTC+01:00)", md
        )
        self.assertIn("- **Convened (Maya):** 13.0.0.0.0 · 4 Ajaw 3 K’ank’in", md)
        self.assertIn("- **Closed (Maya):** 13.0.0.0.1 · 5 Imix’ 4 K’ank’in", md)
        self.assertIn("GMT 584283", md)

    def test_missing_or_bad_timestamps_are_omitted(self) -> None:
        self.assertEqual(eng_mod.calendar_header_lines("Closed", None), [])
        self.assertEqual(eng_mod.calendar_header_lines("Closed", "not a date"), [])


class AjPopJudgeTests(unittest.TestCase):
    def _make_two_seat_session(
        self,
        *,
        format_name: str = "Cooperation",
        judge_seat: cfg_mod.SeatConfig | None = None,
        blind_review: bool = True,
    ) -> eng_mod.Session:
        seat_a = cfg_mod.SeatConfig(
            id="claude-web",
            name="Claude SecretName",
            kind="manual",
            model="claude-opus-secret",
        )
        seat_b = cfg_mod.SeatConfig(
            id="gemini-free",
            name="Gemini SecretName",
            kind="manual",
            model="gemini-secret-model",
        )
        if format_name == "Team competition":
            lineup = [(seat_a, "Team A"), (seat_b, "Team B")]
        else:
            lineup = [(seat_a, None), (seat_b, None)]
        session = eng_mod.create_session(
            format_name=format_name,
            brief="Design a Maya glyph spelling critique workflow.",
            selected_seats=lineup,
            general=cfg_mod.GeneralConfig(blind_review=blind_review),
            skill_catalog=cfg_mod.SkillCatalog(),
            judge_seat=judge_seat,
            blind_review=blind_review,
            rng=random.Random(7),
        )
        r1 = eng_mod.prepare_round(session, 1)
        for alias in list(r1.entries):
            eng_mod.submit_manual_response(
                session, alias, f"Proposal from {alias} with concrete citations."
            )
        r1.frozen = True
        return session

    def test_default_judge_seat_config_round_trip_and_validation(self) -> None:
        cfg = cfg_mod.default_config()
        self.assertEqual(cfg.general.default_judge_seat_id, "")
        cfg.general.default_judge_seat_id = "gemini-free"
        rendered = cfg_mod.serialize_config(cfg)
        reparsed = cfg_mod.parse_toml_text(rendered)
        self.assertEqual(reparsed.general.default_judge_seat_id, "gemini-free")

        # Unknown default_judge_seat_id must fail validation.
        cfg.general.default_judge_seat_id = "does-not-exist"
        with self.assertRaises(cfg_mod.ConfigError):
            cfg_mod.validate_config(cfg)

    def test_validate_session_start_checks_aj_pop_api_key_and_workspace(self) -> None:
        manual_a = cfg_mod.SeatConfig(id="a", name="A", kind="manual")
        manual_b = cfg_mod.SeatConfig(id="b", name="B", kind="manual")
        api_judge = cfg_mod.SeatConfig(
            id="judge-api",
            name="Aj Pop API",
            kind="api",
            provider="gemini",
            model="gemini-2.5-flash",
            api_key_env="MISSING_JUDGE_KEY",
        )
        res = eng_mod.validate_session_start(
            "Cooperation",
            "Brief",
            [(manual_a, None), (manual_b, None)],
            "/tmp",
            judge_seat=api_judge,
            env={},
            secret_resolver=lambda seat, env=None: cfg_mod.SecretResolution(
                ok=False, error=f"Missing key for {seat.name}"
            ),
        )
        self.assertFalse(res.ok)
        self.assertIn("judge-api", res.missing_keys)

    def test_blind_judge_prompt_hides_identities_and_parses_recommendations(self) -> None:
        judge = cfg_mod.SeatConfig(
            id="judge-manual",
            name="Aj Pop Chair",
            kind="manual",
            system_prompt="Be critical of unsupported claims.",
        )
        session = self._make_two_seat_session(judge_seat=judge, blind_review=True)
        state = eng_mod.prepare_judge(session)
        self.assertEqual(state.status, "awaiting_manual")
        self.assertIn("[Popol Nah · Aj Pop Blind Judging · Cooperation]", state.prompt)
        self.assertIn("[Blind Review Rules]", state.prompt)
        self.assertIn("Seat 1", state.prompt)
        self.assertIn("Seat 2", state.prompt)
        # Strict blindness: participant real names and models must never leak.
        self.assertNotIn("Claude SecretName", state.prompt)
        self.assertNotIn("Gemini SecretName", state.prompt)
        self.assertNotIn("claude-opus-secret", state.prompt)
        self.assertNotIn("gemini-secret-model", state.prompt)

        # Parse winner_seat with markdown bold formatting.
        ruling = (
            "## Blind Scorecard\nSeat 2 is stronger.\n\n"
            "**VERDICT_KIND:** winner_seat\n"
            "**WINNER:** Seat 2\n"
            "**SUMMARY:** Better grounded trade-offs.\n"
        )
        eng_mod.submit_manual_judge_response(session, ruling)
        self.assertEqual(state.status, "done")
        self.assertEqual(state.recommendation.kind, "winner_seat")
        self.assertEqual(state.recommendation.winner_aliases, ["Seat 2"])
        self.assertEqual(state.recommendation.summary, "Better grounded trade-offs.")

        # Parse tie & ignore unknown aliases.
        tie_rec = eng_mod.parse_judge_recommendation(
            "VERDICT_KIND: tie\nWINNER: Seat 1, Seat 2, Seat 99\nSUMMARY: Equal merit.",
            session,
        )
        self.assertEqual(tie_rec.kind, "tie")
        self.assertEqual(set(tie_rec.winner_aliases), {"Seat 1", "Seat 2"})

        # winner_team is rejected outside Team competition.
        bad_team = eng_mod.parse_judge_recommendation(
            "VERDICT_KIND: winner_team\nWINNER: Team A\nSUMMARY: Invalid here.",
            session,
        )
        self.assertIsNone(bad_team.kind)

        # Team competition parses winner_team cleanly.
        team_session = self._make_two_seat_session(
            format_name="Team competition", judge_seat=judge, blind_review=True
        )
        team_rec = eng_mod.parse_judge_recommendation(
            "VERDICT_KIND: winner_team\nWINNER: Team B\nSUMMARY: Stronger defense.",
            team_session,
        )
        self.assertEqual(team_rec.kind, "winner_team")
        self.assertEqual(team_rec.winner_team, "Team B")
        self.assertEqual(team_rec.winner_aliases, [])

    def test_automated_aj_pop_worker_and_archive_folio(self) -> None:
        judge = cfg_mod.SeatConfig(
            id="judge-ollama",
            name="DeepSeek Judge",
            kind="ollama",
            endpoint="http://127.0.0.1:11434",
            model="deepseek-r1:latest",
        )
        session = self._make_two_seat_session(judge_seat=judge, blind_review=True)
        eng_mod.prepare_judge(session)

        def fake_opener(req, timeout=0):
            return _FakeHTTPResponse(
                {
                    "message": {
                        "content": (
                            "## Blind Scorecard\nSeat 1 covers edge cases.\n"
                            "VERDICT_KIND: winner_seat\n"
                            "WINNER: Seat 1\n"
                            "SUMMARY: Clearer verification plan."
                        )
                    }
                }
            )

        updates: list[str] = []
        runner = eng_mod.RoundRunner(opener=fake_opener)
        try:
            fut = runner.start_judge_worker(
                session, lambda: updates.append(session.judge.status if session.judge else "")
            )
            self.assertIsNotNone(fut)
            fut.result(timeout=5)
        finally:
            runner.shutdown()

        assert session.judge is not None
        self.assertEqual(session.judge.status, "done")
        self.assertEqual(session.judge.recommendation.kind, "winner_seat")
        self.assertEqual(session.judge.recommendation.winner_aliases, ["Seat 1"])
        self.assertIn("running", updates)
        self.assertIn("done", updates)

        # User overrides Aj Pop and casts verdict for Seat 2.
        eng_mod.cast_verdict(
            session,
            kind="winner_seat",
            winner_aliases=["Seat 2"],
            notes="Overrode Aj Pop due to simpler migration path.",
        )
        with tempfile.TemporaryDirectory() as tmp:
            json_path, md_path = eng_mod.save_session_archive(
                session, archive_dir=Path(tmp)
            )
            saved = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertIn("aj_pop", saved)
            self.assertEqual(saved["aj_pop"]["seat_id"], "judge-ollama")
            self.assertEqual(saved["aj_pop"]["recommendation"]["winner_aliases"], ["Seat 1"])
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("# Popol Nah Session —", md_text)
            self.assertIn("## Aj Pop (Blind Judge)", md_text)
            self.assertIn("DeepSeek Judge", md_text)

            # Leaderboard still aggregates cleanly with Aj Pop in the archive.
            report = eng_mod.aggregate_leaderboard(Path(tmp))
            self.assertEqual(report.total_sessions, 1)
            self.assertEqual(report.eligible_blind_sessions, 1)


if __name__ == "__main__":
    unittest.main()
