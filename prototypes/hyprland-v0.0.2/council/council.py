"""ChaacUX council: local LLM agents that pitch, team up, or work together.

Modes
  pitch  Every agent answers alone; the judge picks the strongest pitch.
  team   Agents split into teams. Inside a team each member improves the
         previous draft; the judge then picks the winning team.
  all    Every agent answers alone; the judge merges them into one answer.

Each agent names a provider from the config:
  anthropic  Claude through the official `anthropic` SDK (pip install anthropic).
             Credentials come from `ant auth login` or ANTHROPIC_API_KEY.
  openai     Any OpenAI-compatible /chat/completions endpoint (OpenAI,
             OpenRouter, Groq, Mistral, DeepSeek, ...). The key is read from
             the environment variable named by `api_key_env`.
  ollama     A local Ollama server (POST /api/chat).
  cli        A command-line agent run once per question, such as OpenCode
             (`opencode run`) or Factory (`droid exec`). `{prompt}` and
             `{model}` in the command are replaced; it runs in an empty
             temporary folder so it cannot touch your files.
Keys are never stored in the config file. A provider with `enabled = false`
is skipped along with its agents, and an agent that fails is dropped from
the round instead of stopping the council.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import sys
import tomllib
from typing import Callable, Iterable
import urllib.request

MODES = ("pitch", "team", "all")
DEFAULT_CONFIG = Path(__file__).with_name("council.toml")


PROVIDER_TYPES = ("anthropic", "openai", "ollama", "cli")


@dataclass(frozen=True)
class Agent:
    name: str
    model: str
    persona: str = ""
    team: str = ""
    provider: str = ""


@dataclass
class Config:
    judge: Agent
    agents: list[Agent] = field(default_factory=list)
    providers: dict[str, dict] = field(default_factory=dict)


def _agent(entry: dict, providers: dict, default_name: str = "") -> Agent:
    provider = entry.get("provider", "")
    if provider not in providers:
        raise ValueError(f"agent {entry.get('name', default_name)!r} uses unknown provider {provider!r}")
    return Agent(entry.get("name", default_name), entry["model"], entry.get("persona", ""),
                 entry.get("team", ""), provider)


def load_config(path: Path | None = None) -> Config:
    path = Path(path or os.environ.get("CHAACUX_COUNCIL_CONFIG") or DEFAULT_CONFIG)
    data = tomllib.loads(path.read_text())
    providers = data.get("providers", {})
    for name, spec in providers.items():
        if spec.get("type") not in PROVIDER_TYPES:
            raise ValueError(f"{path}: provider {name!r} needs type = one of {', '.join(PROVIDER_TYPES)}")
    enabled = {name for name, spec in providers.items() if spec.get("enabled", True)}
    agents = [_agent(a, providers) for a in data.get("agent", []) if a.get("provider") in enabled]
    if len(agents) < 2:
        raise ValueError(f"{path}: the council needs at least two agents on enabled providers")
    judge = _agent({"name": "Judge", **data["judge"]}, providers) if "judge" in data else Agent(
        "Judge", agents[0].model, provider=agents[0].provider)
    return Config(judge=judge, agents=agents, providers=providers)


# A chat function takes (agent, messages) and returns the reply text.
Chat = Callable[[Agent, list[dict]], str]
Emit = Callable[[dict], None]


def _post_json(url: str, payload: dict, headers: dict, timeout: float) -> dict:
    request = urllib.request.Request(url, json.dumps(payload).encode(),
                                     {"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def _with_persona(agent: Agent, messages: list[dict]) -> list[dict]:
    return [{"role": "system", "content": agent.persona}, *messages] if agent.persona else messages


def ollama_chat(spec: dict, timeout: float = 300) -> Chat:
    host = spec.get("host", "http://127.0.0.1:11434").rstrip("/")

    def chat(agent: Agent, messages: list[dict]) -> str:
        reply = _post_json(f"{host}/api/chat", {"model": agent.model, "stream": False,
                           "messages": _with_persona(agent, messages)}, {}, timeout)
        return reply["message"]["content"].strip()
    return chat


def openai_chat(spec: dict, timeout: float = 300) -> Chat:
    base = spec["base_url"].rstrip("/")
    key_env = spec.get("api_key_env", "")

    def chat(agent: Agent, messages: list[dict]) -> str:
        key = os.environ.get(key_env, "") if key_env else ""
        if key_env and not key:
            raise RuntimeError(f"set {key_env} to use provider {agent.provider!r}")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        reply = _post_json(f"{base}/chat/completions", {"model": agent.model,
                           "messages": _with_persona(agent, messages)}, headers, timeout)
        return (reply["choices"][0]["message"]["content"] or "").strip()
    return chat


def anthropic_chat(spec: dict) -> Chat:
    import anthropic  # optional dependency, only needed for Claude agents

    client = anthropic.Anthropic()  # ANTHROPIC_API_KEY or an `ant auth login` profile
    effort = spec.get("effort", "medium")

    def chat(agent: Agent, messages: list[dict]) -> str:
        extra = {"system": agent.persona} if agent.persona else {}
        response = client.beta.messages.create(
            model=agent.model,
            max_tokens=16000,
            output_config={"effort": effort},
            # On a safety decline, let the API rerun the request on a suitable model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=messages,
            **extra,
        )
        if response.stop_reason == "refusal":
            return "(declined to answer)"
        return "".join(b.text for b in response.content if b.type == "text").strip()
    return chat


def _transcript(agent: Agent, messages: list[dict]) -> str:
    parts = [agent.persona] if agent.persona else []
    parts += [m["content"] for m in messages]
    return "\n\n".join(parts)


def cli_chat(spec: dict, timeout: float = 600) -> Chat:
    import subprocess
    import tempfile

    command = list(spec["command"])

    def chat(agent: Agent, messages: list[dict]) -> str:
        args = [part.replace("{model}", agent.model).replace("{prompt}", _transcript(agent, messages))
                for part in command]
        with tempfile.TemporaryDirectory(prefix="chaacux-council-") as scratch:
            done = subprocess.run(args, cwd=scratch, capture_output=True, text=True,
                                  timeout=timeout, stdin=subprocess.DEVNULL)
        if done.returncode != 0:
            raise RuntimeError(f"{args[0]} exited {done.returncode}: {done.stderr.strip()[:300]}")
        return done.stdout.strip()
    return chat


BACKENDS = {"anthropic": lambda spec: anthropic_chat(spec),
            "cli": lambda spec: cli_chat(spec),
            "openai": lambda spec: openai_chat(spec),
            "ollama": lambda spec: ollama_chat(spec)}


def provider_chat(providers: dict[str, dict]) -> Chat:
    """Route each agent to its provider's backend, created on first use."""
    cache: dict[str, Chat] = {}

    def chat(agent: Agent, messages: list[dict]) -> str:
        if agent.provider not in cache:
            spec = providers[agent.provider]
            cache[agent.provider] = BACKENDS[spec["type"]](spec)
        return cache[agent.provider](agent, messages)
    return chat


def _ask(chat: Chat, agent: Agent, text: str) -> str:
    return chat(agent, [{"role": "user", "content": text}])


def _parallel(chat: Chat, agents: Iterable[Agent], text: str, emit: Emit) -> dict[str, str]:
    agents = list(agents)
    for agent in agents:
        emit({"type": "thinking", "agent": agent.name})
    with ThreadPoolExecutor(max_workers=len(agents)) as pool:
        futures = {agent.name: pool.submit(_ask, chat, agent, text) for agent in agents}
        answers = {}
        for name, future in futures.items():
            try:
                answers[name] = future.result()
            except Exception as error:  # one broken provider shouldn't end the round
                emit({"type": "agent_error", "agent": name, "text": str(error)})
                continue
            emit({"type": "answer", "agent": name, "text": answers[name]})
    if not answers:
        raise RuntimeError("no agent answered")
    return answers


def _numbered(entries: dict[str, str]) -> tuple[str, list[str]]:
    names = list(entries)
    text = "\n\n".join(f"[{i}] {name}:\n{entries[name]}" for i, name in enumerate(names, 1))
    return text, names


def _pick(reply: str, names: list[str]) -> str | None:
    match = re.search(r"WINNER:\s*\[?(\d+)\]?", reply, re.IGNORECASE)
    if match and 1 <= int(match.group(1)) <= len(names):
        return names[int(match.group(1)) - 1]
    return None


def _judge_pick(chat: Chat, judge: Agent, prompt: str, entries: dict[str, str], kind: str, emit: Emit) -> dict:
    text, names = _numbered(entries)
    emit({"type": "thinking", "agent": judge.name})
    reply = _ask(chat, judge, (
        f"Prompt:\n{prompt}\n\nCompeting {kind}:\n\n{text}\n\n"
        "Compare them on correctness, usefulness and clarity. Explain briefly, "
        "then end with one line exactly like: WINNER: [n]"
    ))
    result = {"type": "verdict", "agent": judge.name, "winner": _pick(reply, names), "text": reply}
    emit(result)
    return result


def run_pitch(cfg: Config, prompt: str, chat: Chat, emit: Emit) -> dict:
    answers = _parallel(chat, cfg.agents, prompt, emit)
    return _judge_pick(chat, cfg.judge, prompt, answers, "pitches", emit)


def teams_of(agents: list[Agent]) -> dict[str, list[Agent]]:
    teams: dict[str, list[Agent]] = {}
    if any(a.team for a in agents):
        for agent in agents:
            teams.setdefault(agent.team or agent.name, []).append(agent)
    else:  # no teams configured: split the list in two
        half = (len(agents) + 1) // 2
        teams = {"A": agents[:half], "B": agents[half:]}
    if len(teams) < 2:
        raise ValueError("team mode needs agents on at least two teams")
    return teams


def _team_draft(chat: Chat, team: str, members: list[Agent], prompt: str, emit: Emit) -> str:
    draft = ""
    for agent in members:
        emit({"type": "thinking", "agent": agent.name, "team": team})
        try:
            if not draft:
                reply = _ask(chat, agent, prompt)
            else:
                reply = _ask(chat, agent, (
                    f"Prompt:\n{prompt}\n\nYour teammate's draft:\n{draft}\n\n"
                    "Improve the draft: fix mistakes, fill gaps, keep what works. "
                    "Reply with the full improved answer only."
                ))
        except Exception as error:  # skip a failing teammate, keep the draft
            emit({"type": "agent_error", "agent": agent.name, "team": team, "text": str(error)})
            continue
        draft = reply
        emit({"type": "answer", "agent": agent.name, "team": team, "text": draft})
    return draft


def run_team(cfg: Config, prompt: str, chat: Chat, emit: Emit) -> dict:
    teams = teams_of(cfg.agents)
    with ThreadPoolExecutor(max_workers=len(teams)) as pool:
        futures = {t: pool.submit(_team_draft, chat, t, m, prompt, emit) for t, m in teams.items()}
        drafts = {f"Team {t}": f.result() for t, f in futures.items()}
    drafts = {t: d for t, d in drafts.items() if d}
    if not drafts:
        raise RuntimeError("no team produced an answer")
    return _judge_pick(chat, cfg.judge, prompt, drafts, "team answers", emit)


def run_all(cfg: Config, prompt: str, chat: Chat, emit: Emit) -> dict:
    answers = _parallel(chat, cfg.agents, prompt, emit)
    text, _ = _numbered(answers)
    emit({"type": "thinking", "agent": cfg.judge.name})
    merged = _ask(chat, cfg.judge, (
        f"Prompt:\n{prompt}\n\nAnswers from the council:\n\n{text}\n\n"
        "Write one combined answer that keeps the best points of each and "
        "resolves disagreements. Reply with the answer only."
    ))
    result = {"type": "synthesis", "agent": cfg.judge.name, "text": merged}
    emit(result)
    return result


RUNNERS = {"pitch": run_pitch, "team": run_team, "all": run_all}


def run(mode: str, prompt: str, cfg: Config, chat: Chat | None = None, emit: Emit | None = None) -> dict:
    if mode not in RUNNERS:
        raise ValueError(f"unknown mode {mode!r}; choose one of {', '.join(MODES)}")
    emit = emit or (lambda event: None)
    chat = chat or provider_chat(cfg.providers)
    emit({"type": "start", "mode": mode, "agents": [a.name for a in cfg.agents]})
    try:
        result = RUNNERS[mode](cfg, prompt, chat, emit)
    except Exception as error:  # surface network and model errors to the UI
        emit({"type": "error", "text": str(error)})
        raise
    emit({"type": "done"})
    return result


def _print_event(event: dict) -> None:
    kind = event["type"]
    if kind == "answer":
        team = f" ({event['team']})" if event.get("team") else ""
        print(f"\n== {event['agent']}{team} ==\n{event['text']}")
    elif kind == "verdict":
        print(f"\n== Verdict ==\n{event['text']}\n\nWinner: {event['winner'] or 'unclear'}")
    elif kind == "synthesis":
        print(f"\n== Council answer ==\n{event['text']}")
    elif kind == "agent_error":
        print(f"!! {event['agent']} dropped: {event['text']}", file=sys.stderr)
    elif kind == "thinking":
        print(f"... {event['agent']} is thinking", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prompt")
    parser.add_argument("--mode", choices=MODES, default="pitch")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--jsonl", action="store_true", help="print one JSON event per line")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    emit = (lambda e: print(json.dumps(e), flush=True)) if args.jsonl else _print_event
    try:
        run(args.mode, args.prompt, cfg, emit=emit)
    except (OSError, RuntimeError, ImportError) as error:
        print(f"council: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
