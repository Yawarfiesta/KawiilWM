import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import council
from council import Agent, Config


def fake_chat(log, verdict="WINNER: [2]"):
    lock = threading.Lock()

    def chat(agent, messages):
        text = messages[-1]["content"]
        with lock:
            log.append((agent.name, text))
        if agent.name == "Judge":
            return "merged answer" if "combined answer" in text else f"reasons\n{verdict}"
        if "teammate's draft" in text:
            return f"{agent.name} improved"
        return f"{agent.name} answer"
    return chat


def config(teams=True):
    names = ["A1", "A2", "B1", "B2"]
    agents = [Agent(n, "m", team=(n[0] if teams else "")) for n in names]
    return Config(Agent("Judge", "m"), agents)


class CouncilTests(unittest.TestCase):
    def test_pitch_judge_picks_numbered_winner(self):
        log, events = [], []
        result = council.run("pitch", "q", config(), fake_chat(log), events.append)
        self.assertEqual(result["winner"], "A2")
        self.assertEqual([e["type"] for e in events][0], "start")
        self.assertEqual(events[-1]["type"], "done")
        self.assertEqual(sum(1 for e in events if e["type"] == "answer"), 4)

    def test_pitch_unclear_winner_is_none(self):
        result = council.run("pitch", "q", config(), fake_chat([], verdict="no idea"))
        self.assertIsNone(result["winner"])

    def test_pitch_out_of_range_winner_is_none(self):
        result = council.run("pitch", "q", config(), fake_chat([], verdict="WINNER: [9]"))
        self.assertIsNone(result["winner"])

    def test_team_members_refine_in_order(self):
        log, events = [], []
        result = council.run("team", "q", config(), fake_chat(log), events.append)
        drafts = {e["agent"]: e["text"] for e in events if e["type"] == "answer"}
        self.assertEqual(drafts["A1"], "A1 answer")
        self.assertEqual(drafts["A2"], "A2 improved")
        self.assertEqual(result["winner"], "Team B")

    def test_team_without_labels_splits_in_two(self):
        teams = council.teams_of(config(teams=False).agents)
        self.assertEqual([len(m) for m in teams.values()], [2, 2])

    def test_team_needs_two_teams(self):
        agents = [Agent("x", "m", team="t"), Agent("y", "m", team="t")]
        with self.assertRaises(ValueError):
            council.teams_of(agents)

    def test_all_synthesizes(self):
        events = []
        result = council.run("all", "q", config(), fake_chat([]), events.append)
        self.assertEqual(result, {"type": "synthesis", "agent": "Judge", "text": "merged answer"})

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            council.run("brawl", "q", config(), fake_chat([]))

    def test_error_is_emitted(self):
        events = []

        def broken(agent, messages):
            raise OSError("refused")
        with self.assertRaises(RuntimeError):
            council.run("all", "q", config(), broken, events.append)
        self.assertEqual(sum(e["type"] == "agent_error" for e in events), 4)
        self.assertEqual(events[-1], {"type": "error", "text": "no agent answered"})

    def test_default_config_skips_disabled_provider(self):
        cfg = council.load_config(Path(council.__file__).with_name("council.toml"))
        self.assertEqual([a.name for a in cfg.agents], ["Chaac", "Kawiil", "Ixchel", "Kinich"])
        self.assertEqual(cfg.judge.model, "claude-opus-5-5")
        self.assertEqual(set(council.teams_of(cfg.agents)), {"rain", "maize"})

    def test_unknown_provider_rejected(self):
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as f:
            f.write('[providers.x]\ntype = "openai"\nbase_url = "http://x"\n'
                    '[[agent]]\nname = "a"\nprovider = "x"\nmodel = "m"\n'
                    '[[agent]]\nname = "b"\nprovider = "nope"\nmodel = "m"\n')
        with self.assertRaises(ValueError):
            council.load_config(Path(f.name))

    def test_failing_agent_is_dropped(self):
        events = []
        base = fake_chat([])

        def flaky(agent, messages):
            if agent.name == "B1":
                raise RuntimeError("no key")
            return base(agent, messages)
        result = council.run("pitch", "q", config(), flaky, events.append)
        self.assertIn({"type": "agent_error", "agent": "B1", "text": "no key"}, events)
        self.assertEqual(result["winner"], "A2")
        self.assertNotIn("B1", [e.get("agent") for e in events if e["type"] == "answer"])

    def test_failing_teammate_keeps_draft(self):
        log = []
        base = fake_chat(log)

        def flaky(agent, messages):
            if agent.name == "A2":
                raise RuntimeError("down")
            return base(agent, messages)
        council.run("team", "q", config(), flaky)
        judge_prompt = [text for name, text in log if name == "Judge"][0]
        self.assertIn("Team A:\nA1 answer", judge_prompt)
        self.assertIn("Team B:\nB2 improved", judge_prompt)

    def test_cli_backend_substitutes_prompt(self):
        chat = council.cli_chat({"command": [sys.executable, "-c",
                                             "import sys; print(sys.argv[1].upper())", "{prompt}"]})
        reply = chat(Agent("x", "m", persona="be brief"), [{"role": "user", "content": "hi"}])
        self.assertEqual(reply, "BE BRIEF\n\nHI")

    def test_cli_backend_reports_failure(self):
        chat = council.cli_chat({"command": [sys.executable, "-c", "import sys; sys.exit(3)"]})
        with self.assertRaises(RuntimeError):
            chat(Agent("x", "m"), [{"role": "user", "content": "hi"}])

    def test_openai_backend_needs_key(self):
        chat = council.openai_chat({"base_url": "http://127.0.0.1:9", "api_key_env": "CHAACUX_TEST_UNSET"})
        os.environ.pop("CHAACUX_TEST_UNSET", None)
        with self.assertRaises(RuntimeError):
            chat(Agent("x", "m", provider="p"), [{"role": "user", "content": "hi"}])


if __name__ == "__main__":
    unittest.main()
