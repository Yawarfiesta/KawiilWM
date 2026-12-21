# Popol Nah (The Council) — Design spec & milestone plan

**Proposed:** 14 December 2026 · **Updated:** 16 December 2026 · **Status:** Implemented (Popol Nah + Aj Pop blind judge)

Extend the local GTK3 prototype in [council.py](../../components/ribbon/council.py)
(launched from [shell.py](../../components/ribbon/shell.py) as **Popol Nah**) in **KawiilWM**
(`~/Projects/KawiilWM`, Hyprland session) into a configurable, hybrid
multi-model/agent orchestrator with per-seat skill assignment, step-gated
execution, **blind peer review**, and an optional **Aj Pop** blind judge seat
whose advisory ruling the user confirms or overrides before identity reveal.

> [!NOTE]
> Earlier council experiments in [prototypes/hyprland-v0.0.2/council/](../../prototypes/hyprland-v0.0.2/council/)
> serve as read-only prior art (reusable CLI command patterns and provider
> endpoint notes). Keep `prototypes/` unmodified and implement active work under
> `components/ribbon/`.

---

## Core design decisions

1. **Hybrid orchestrator.** Automated seats (local Ollama, remote APIs, and CLI
   agents) execute concurrently in background workers, while web-only seats
   (ChatGPT, Claude, Antigravity) participate as first-class manual handoff
   slots.
2. **Declarative config + GTK editor.** Seats, backends, and skill roots live in
   `~/.config/kawiilwm/council/config.toml` (parsed via Python's stdlib
   `tomllib`), paired with a GTK editor inside The Council window for editing
   without leaving the UI.
3. **Two-level skills.** Each seat has default skills saved in its profile, plus
   per-session overrides in the planner so a session can run either symmetric
   rules or asymmetric lenses (e.g. Red Team vs. Architect). Skills resolve from
   standard `SKILL.md` directories or standalone Markdown files.
4. **Read-only CLI grounding by default.** CLI agents (`OpenCode`,
   `Factory Droid`, etc.) run with read-only workspace access so they can inspect
   files and back up claims without mutating the repository. Applying edits with
   a winning CLI agent requires an explicit opt-in action *after* the user
   casts their verdict.
5. **Signature differentiator — Blind peer review & Aj Pop judging.** During
   critique, rebuttal, and judging rounds, all proposals are anonymized (`Seat 1`,
   `Seat 2`, …) so peer models, **Aj Pop** (the optional dedicated blind judge
   seat configured via `general.default_judge_seat_id` or chosen per session),
   and the user judge arguments on merit rather than brand reputation. Aj Pop
   scores the anonymized transcripts and recommends a verdict, which the user
   confirms or overrides before seat identities, models, and attached skills are
   revealed.
6. **Step-gated round cards.** Each round runs automated seats in parallel while
   rendering one-click **Copy prompt** + **Paste response** cards for manual web
   seats. Once all seats respond (or the user advances with surviving seats),
   the engine freezes the round and builds anonymized packets for the next round.
7. **Local archive & blind leaderboard.** Completed sessions save to
   `~/.local/share/kawiilwm/council/sessions/` as JSON (canonical record, blind
   alias mapping, and verdict) and Markdown (readable folio transcript). A local
   leaderboard aggregates blind win rates by seat, model, skill set, and format.
8. **No secrets in config.** API seats reference environment variables
   (`api_key_env = "GEMINI_API_KEY"`) with an optional `secret-tool` / Secret
   Service keyring fallback (`api_key_keyring`), keeping `config.toml` safe to
   back up or version-control.

---

## Configuration & data contracts

### 1. `~/.config/kawiilwm/council/config.toml` schema

```toml
version = 1

[general]
default_format = "Cooperation"
blind_review = true
archive_dir = "~/.local/share/kawiilwm/council/sessions"
timeout_seconds = 180
skill_roots = [
  "~/.config/kawiilwm/council/skills",
  "~/.agents/skills",
]

[[seats]]
id = "deepseek-r1-local"
name = "DeepSeek R1"
kind = "ollama"
access_label = "Local · Ollama"
enabled = true
endpoint = "http://127.0.0.1:11434"
model = "deepseek-r1:latest"
default_skills = []
system_prompt = ""
timeout_seconds = 240

[[seats]]
id = "gemini-free"
name = "Gemini"
kind = "api"
provider = "gemini"
access_label = "API free tier"
enabled = true
model = "gemini-2.5-flash"
base_url = ""
api_key_env = "GEMINI_API_KEY"
api_key_keyring = "kawiilwm/gemini"
default_skills = []
system_prompt = ""
timeout_seconds = 120

[[seats]]
id = "opencode-cli"
name = "OpenCode"
kind = "cli"
access_label = "CLI"
enabled = true
command = ["opencode", "run", "{prompt}"]
workspace_mode = "readonly"
skill_delivery = "prompt"
default_skills = []
system_prompt = ""
timeout_seconds = 300

[[seats]]
id = "claude-web"
name = "Claude"
kind = "manual"
access_label = "Web · Manual handoff"
enabled = true
default_skills = []
system_prompt = ""
```

#### Field reference

| Section | Key | Type | Required / Default | Allowed values & notes |
| --- | --- | --- | --- | --- |
| root | `version` | `int` | Required (`1`) | Schema version; reject unknown major versions with a clear error. |
| `[general]` | `default_format` | `str` | `"Cooperation"` | `"Cooperation"`, `"Team competition"`, or `"Death match"`. |
| `[general]` | `blind_review` | `bool` | `true` | Enables seat anonymization (`Seat 1..N`) across R2–Verdict. |
| `[general]` | `archive_dir` | `str` | `"~/.local/share/kawiilwm/council/sessions"` | Expanded via `Path.expanduser()`. |
| `[general]` | `timeout_seconds` | `int` | `180` | Default per-seat timeout for automated calls (`10`–`1800`). |
| `[general]` | `skill_roots` | `list[str]` | `["~/.config/kawiilwm/council/skills", "~/.agents/skills"]` | Ordered list of directories scanned for skills. |
| `[general]` | `theme` | `str` | `"living"` | `"living"` or `"dead"` (Council of the Dead). Changes window text and styling only; prompts are identical in both themes. See [council-master-sheet.md](council-master-sheet.md) Part F. |
| `[[seats]]` | `id` | `str` | Required, unique | Slug (`[a-z0-9_-]+`) used in config, overrides, and archives. |
| `[[seats]]` | `name` | `str` | Required | Display name shown in planner and post-reveal verdict. |
| `[[seats]]` | `kind` | `str` | Required | `"ollama"`, `"api"`, `"cli"`, or `"manual"`. |
| `[[seats]]` | `access_label` | `str` | `""` | Cost/tier badge (e.g. `"Local · Ollama"`, `"Metered API"`, `"Web"`). |
| `[[seats]]` | `enabled` | `bool` | `true` | Disabled seats stay in config but are hidden from session lineup. |
| `[[seats]]` | `default_skills` | `list[str]` | `[]` | Ordered list of skill `id`s attached by default. |
| `[[seats]]` | `system_prompt` | `str` | `""` | Optional persistent persona/mandate prepended after skills. |
| `[[seats]]` | `timeout_seconds` | `int` | Inherits `[general]` | Per-seat override (`ollama`, `api`, `cli`). |
| `ollama` | `endpoint` | `str` | `"http://127.0.0.1:11434"` | Base URL for Ollama HTTP API (`/api/chat`). |
| `ollama` | `model` | `str` | Required | Ollama model tag (e.g. `"deepseek-r1:latest"`). |
| `api` | `provider` | `str` | Required | `"gemini"`, `"openai_compat"`, or `"anthropic"`. |
| `api` | `model` | `str` | Required | Upstream model identifier. |
| `api` | `base_url` | `str` | `""` | Optional custom endpoint (required when `provider = "openai_compat"` unless defaulting to OpenAI; e.g. `https://generativelanguage.googleapis.com/v1beta/openai` for Gemini's OpenAI-compatible endpoint alongside native Gemini API). |
| `api` | `api_key_env` | `str` | `""` | Environment variable name holding the key. |
| `api` | `api_key_keyring` | `str` | `""` | Keyring lookup key (`secret-tool lookup service kawiilwm-council key <value>`). |
| `cli` | `command` | `list[str]` | Required | Argv template (e.g. `["opencode", "run", "{prompt}"]` or Factory Droid `["droid", "exec", "{prompt}"]` — read-only by default unless `--auto` is given, using `FACTORY_API_KEY`). Replaces `{prompt}` when present, otherwise passes prompt via stdin. |
| `cli` | `workspace_mode` | `str` | `"readonly"` | `"readonly"` (grounding allowed, no mutations) or `"none"`. |
| `cli` | `skill_delivery` | `str` | `"prompt"` | `"prompt"` (inline `[Active Skills]` block) or `"flag"` (pass `--skill <path>` per CLI conventions). |

#### TOML serialization & atomic save contract

- Python 3.15 provides read-only `tomllib` in the standard library and `tomli_w`
  is not installed. `council_config.py` must include a small, deterministic TOML
  serializer covering only this fixed schema (scalars, string arrays, `[general]`,
  and `[[seats]]`).
- Before writing to disk, every save **must** round-trip validate the rendered
  TOML string with `tomllib.loads()`.
- Writes go to a sibling temporary file in `~/.config/kawiilwm/council/` and
  commit atomically via `os.replace()`.
- **Malformed config protection:** If an existing hand-edited `config.toml`
  fails `tomllib.loads()`, The Council must **never** overwrite it on startup.
  Display the exact `TOMLDecodeError` message (including line/column) in the UI,
  preserve the on-disk file intact, and offer a read-only fallback or explicit
  "Open config path" hint.
- **First-run seed:** Only when `config.toml` does not exist does `council_config.py`
  create it, seeded with the original 9 seats from `council.py` (`ChatGPT`,
  `Claude`, `Antigravity`, `DeepSeek R1`, `Gemini`, `DeepSeek`, `Grok`,
  `OpenCode`, `Factory Droid`).

---

### 2. Skill discovery & `SKILL.md` contract

- Scan `skill_roots` in declared order:
  1. Directory skills: `<root>/<skill-id>/SKILL.md`
  2. Standalone Markdown skills (inside `~/.config/kawiilwm/council/skills/`):
     `<root>/<skill-id>.md`
- **Duplicate IDs:** First match in `skill_roots` order wins; record a
  non-fatal duplicate warning so the GTK Skills view can show a badge and source
  path.
- **Metadata parsing (stdlib-only, no PyYAML):**
  - If the file begins with `---` on line 1, read lines until the closing `---`
    and extract `name:` and `description:` (stripping matching surrounding
    quotes).
  - Fallback `name`: first `# Heading` line, or `skill-id`.
  - Fallback `description`: first non-empty paragraph line after the heading (or
    `""`).
  - Strip the frontmatter block from the injected body so prompt tokens are not
    wasted on YAML delimiters.
- **Size guardrail:** If the combined UTF-8 byte size of active skills for a
  seat exceeds `16 KiB` (`16384` bytes), show a soft warning badge in the planner
  and editor (`"Large skill payload: N KiB"`). Never silently truncate skill
  instructions.

---

### 3. Secret resolution contract

For any active seat with `kind = "api"` (and only at preflight or round execution
time — never on startup or config listing):

1. Check `os.environ.get(seat.api_key_env)` if `api_key_env` is non-empty and
   strip whitespace.
2. If empty/unset and `api_key_keyring` is non-empty, run:
   `secret-tool lookup service kawiilwm-council key <api_key_keyring>`
   with a 3-second timeout.
3. If both yield empty output or `secret-tool` exits non-zero, fail preflight
   for that seat with a `Missing key` status badge and display setup commands:
   - `export <api_key_env>="..."` (when `api_key_env` is configured)
   - `secret-tool store --label="KawiilWM Council (<seat.name>)" service kawiilwm-council key <api_key_keyring>`
4. **Confidentiality rule:** Resolved keys live strictly in memory for the
   duration of the HTTP request and must never be written to logs, GTK labels,
   copied prompts, or session archives.

---

### 4. Session archive schema (`.json` & `.md`)

Completed (and explicitly aborted mid-round) sessions save atomically to
`<archive_dir>/<YYYYMMDD-HHMMSS>-<slug>.json` and `<YYYYMMDD-HHMMSS>-<slug>.md`
(collision suffix `-2`, `-3` if needed).

#### Canonical JSON schema (`schema_version = 1`)

```json
{
  "schema_version": 1,
  "session_id": "20261214-225500-waybar-focus-bug",
  "created_at": "2026-12-14T22:55:00+01:00",
  "completed_at": "2026-12-14T23:01:12+01:00",
  "format": "Cooperation",
  "blind_review": true,
  "brief": "Compare options for ...",
  "workspace_path": "/home/zzz/Projects/KawiilWM",
  "participants": [
    {
      "alias": "Seat 1",
      "team": null,
      "seat_id": "deepseek-r1-local",
      "seat_name": "DeepSeek R1",
      "kind": "ollama",
      "model": "deepseek-r1:latest",
      "provider": null,
      "active_skills": ["kawiilwm-review"]
    }
  ],
  "rounds": [
    {
      "round_index": 1,
      "stage_name": "Independent proposals",
      "started_at": "2026-12-14T22:55:04+01:00",
      "completed_at": "2026-12-14T22:56:18+01:00",
      "entries": [
        {
          "alias": "Seat 1",
          "status": "done",
          "prompt_sha256": "e3b0c442...",
          "response": "...",
          "error": null,
          "duration_ms": 14200,
          "skipped": false
        }
      ]
    }
  ],
  "verdict": {
    "kind": "winner_seat",
    "winner_aliases": ["Seat 1"],
    "winner_team": null,
    "notes": "Most concrete edge-case coverage.",
    "revealed_at": "2026-12-14T23:01:12+01:00"
  },
  "post_verdict_apply": {
    "triggered": false,
    "seat_id": null,
    "command": null,
    "exit_code": null
  }
}
```

- `verdict.kind` is one of `"winner_seat"`, `"winner_team"`, `"consensus"`,
  `"tie"`, or `"aborted"`.
- Companion `.md` folio contains: session header (`Format`, `Date`, `Blind: Yes/No`,
  `Workspace`), `## Shared brief`, `## Participants (Post-Reveal)` mapping table,
  each round under `## Round N — <stage_name>` with `### <alias> (<revealed seat_name> · <skills>)`,
  and `## Verdict & Notes`.

---

### 5. Blind leaderboard aggregation rules

The **Leaderboard** view reads all valid `*.json` files under `archive_dir`
(skipping corrupt files with a counter rather than crashing; no separate DB):

- **Eligibility:** Only sessions with `blind_review == true` and
  `verdict.kind in ("winner_seat", "winner_team", "tie")` count toward blind
  win-rate statistics. `consensus` verdicts are tallied in a separate
  `Consensus` count; `aborted` and non-blind sessions are excluded from win-rate
  denominators.
- **Scoring:**
  - `winner_seat`: `1.0` win for each alias in `winner_aliases`; `0.0` for other
    participants who completed at least Round 1.
  - `winner_team`: `1.0` win for each participant on `winner_team` who completed
    at least Round 1; `0.0` for opposing team.
  - `tie`: `0.5` credit for each alias in `winner_aliases`; `0.0` for others.
  - `win_rate = (wins + 0.5 * ties) / eligible_sessions`
- **Grouping & filters:** Groupable by:
  1. `Seat + Model` (`seat_id`, `model`)
  2. `Skill set` (canonical sorted tuple of `active_skills`, or `(none)`)
  3. `Format` (`Cooperation`, `Team competition`, `Death match`)
- **Low-sample indicator:** Rows with `eligible_sessions < 5` display a muted
  `low sample` tag so early noise is not over-interpreted.

---

## Prompt templates (verbatim contracts)

All automated and manual-handoff prompts are assembled deterministically by
`council_engine.py`. Blank optional sections (`{{SKILLS_BLOCK}}`,
`{{SYSTEM_PROMPT_BLOCK}}`, `{{WORKSPACE_NOTE}}`) are omitted cleanly with no
extra blank headers.

### Common reusable blocks

#### `{{SYSTEM_PROMPT_BLOCK}}` (when `seat.system_prompt.strip()` is non-empty)
```text
[Seat Mandate]
{{seat.system_prompt}}
```

#### `{{SKILLS_BLOCK}}` (when active skills are non-empty and `skill_delivery != "flag"`)
```text
[Active Skills]
Apply the following skill instructions strictly for your analysis in this round.

### Skill: {{skill.name}} ({{skill.id}})
{{skill.body}}
```
*(Repeated for each active skill in configured order.)*

#### `{{WORKSPACE_NOTE}}` (for `cli` seats with `workspace_mode == "readonly"`)
```text
[Workspace Grounding — Read-Only]
Working directory: {{workspace_path}}
You have read-only access to inspect files in this workspace to verify claims.
Do NOT modify, create, or delete any files, and do NOT run state-changing or destructive commands.
Cite concrete file paths and symbol/line references when making codebase claims.
```

#### `{{BLIND_RULES_BLOCK}}` (included in Round 2+ whenever `blind_review == true`)
```text
[Blind Review Rules]
- Proposals in this session are anonymized.
- Never state, guess, or refer to your own model name, vendor, or seat identity, nor anyone else's.
- Refer to participants strictly by their blind labels (e.g. Seat 1, Team A · Seat 2, Opponent).
- Judge strictly on technical accuracy, evidence, completeness, and trade-offs.
```

---

### Format 1: Cooperation

#### Round 1 — Independent proposals
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{WORKSPACE_NOTE}}
[Council Session · Cooperation · Round 1: Independent Proposal]
You are participating in an independent first round. Do not hedge around unseen peers.

[Shared Brief]
{{brief}}

[Required Response Structure]
## Recommendation
State your concrete recommendation or solution clearly.

## Rationale & Evidence
Explain why this approach works and cite concrete facts, trade-offs, or workspace observations.

## Key Risks & Assumptions
List the main failure modes, unknowns, or assumptions that could invalidate your recommendation.
```

#### Round 2 — Blind peer review
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{WORKSPACE_NOTE}}
{{BLIND_RULES_BLOCK}}
[Council Session · Cooperation · Round 2: Blind Peer Review]
Your anonymous label for this session is: {{own_alias}}.

[Shared Brief]
{{brief}}

[Your Round 1 Proposal ({{own_alias}})]
{{own_r1_response}}

[Peer Round 1 Proposals]
{{peer_r1_blocks}}
(Each block formatted as:
--- {{peer_alias}} ---
{{peer_r1_response}})

[Required Response Structure]
## Agreements
Where do the proposals converge on solid ground?

## Critiques by Seat
For each peer label, identify concrete flaws, blind spots, or unsupported claims.

## Strongest Ideas to Adopt
Which specific ideas from peers (by blind label) improve on your own Round 1 proposal?

## Revised Stance
State your updated recommendation after reviewing the peers.
```

#### Round 3 — Shared synthesis (Chair seat)
*(Runs on a user-selected Chair seat, defaulting to the first available automated
seat, or skipped when the user chooses to judge directly from Round 2.)*
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{BLIND_RULES_BLOCK}}
[Council Session · Cooperation · Round 3: Shared Synthesis]
You are acting as the anonymous synthesis chair. Produce a balanced, decision-ready synthesis without inventing facts outside the brief and round transcripts.

[Shared Brief]
{{brief}}

[Round 1 & Round 2 Transcripts (Anonymized)]
{{all_r1_and_r2_blocks}}

[Required Response Structure]
## Consensus Answer
Synthesize the strongest combined solution supported by the council.

## Unresolved Trade-offs
Highlight genuine disagreements or mutually exclusive options that the user must decide.

## Key Contributions by Blind Alias
Credit the decisive insights or catches to their blind labels (Seat 1, Seat 2, …).
```

---

### Format 2: Team competition

#### Round 1 — Team proposals
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{WORKSPACE_NOTE}}
[Council Session · Team Competition · Round 1: Team Proposal]
You are assigned to {{own_team}} (anonymous label: {{own_alias}}).
Develop the strongest possible proposal for {{own_team}}.

[Shared Brief]
{{brief}}

[Required Response Structure]
## Team Proposal
Present your concrete solution clearly.

## Supporting Evidence
Provide technical reasoning, implementation details, or verified workspace evidence.

## Anticipated Objections
Identify the strongest objection the opposing team is likely to raise and address it preemptively.
```

#### Round 2 — Cross-team critique
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{WORKSPACE_NOTE}}
{{BLIND_RULES_BLOCK}}
[Council Session · Team Competition · Round 2: Cross-Team Critique]
You are on {{own_team}} (anonymous label: {{own_alias}}).

[Shared Brief]
{{brief}}

[Your Team's Round 1 Proposals ({{own_team}})]
{{own_team_r1_blocks}}

[Opposing Team's Round 1 Proposals ({{opposing_team}})]
{{opposing_team_r1_blocks}}

[Required Response Structure]
## Critique of {{opposing_team}}
Attack the weakest assumptions, missing edge cases, and flawed trade-offs in {{opposing_team}}'s proposals (cite blind labels).

## Defense & Refinement for {{own_team}}
Strengthen {{own_team}}'s position by incorporating valid ideas and closing any gaps exposed by comparison.
```

#### Round 3 — Final answers
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{WORKSPACE_NOTE}}
{{BLIND_RULES_BLOCK}}
[Council Session · Team Competition · Round 3: Final Answer]
You are on {{own_team}} (anonymous label: {{own_alias}}). Deliver your final, self-contained answer for the user's decision.

[Shared Brief]
{{brief}}

[Round 2 Cross-Team Critiques]
{{all_r2_blocks}}

[Required Response Structure]
## Final Answer
Deliver {{own_team}}'s complete, actionable final answer.

## Why This Beats {{opposing_team}}
Summarize the decisive advantages over {{opposing_team}}'s approach.

## Accepted Trade-offs
State honestly what your approach trades away or leaves as a risk.
```

---

### Format 3: Death match

#### Round 1 — Opening answers
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{WORKSPACE_NOTE}}
[Council Session · Death Match · Round 1: Opening Answer]
You are one of two duelists competing head-to-head. Commit to a sharp, decisive, non-hedging answer.

[Shared Brief]
{{brief}}

[Required Response Structure]
## Position
State your chosen approach unequivocally.

## Core Argument
Present your strongest end-to-end reasoning and concrete plan.

## Key Evidence
Provide verifiable facts, constraints, or workspace citations backing your position.
```

#### Round 2 — Blind rebuttals
```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
{{WORKSPACE_NOTE}}
{{BLIND_RULES_BLOCK}}
[Council Session · Death Match · Round 2: Rebuttal]
You are competing head-to-head against a single anonymous Opponent.

[Shared Brief]
{{brief}}

[Your Round 1 Opening]
{{own_r1_response}}

[Opponent's Round 1 Opening]
{{opponent_r1_response}}

[Required Response Structure]
## Direct Rebuttal
Expose the core flaws, unstated risks, or weaker trade-offs in the Opponent's opening.

## Defense of Position
Address the strongest points in the Opponent's proposal and explain why your position still holds.

## Closing Case
Give a concise final summary for the judge.
```

#### Round 3 — Your decision
- No extra automated LLM round runs by default in `Death match`; Round 3 displays
  both anonymized Opening + Rebuttal threads side by side so the user selects
  the winning duelist (or declares a tie) before reveal.

---

### Post-verdict CLI apply handoff (Milestone 4)

Triggered **only** after the user explicitly casts a verdict, reveals identities,
and confirms the "Apply winning plan with `<cli_seat.name>`" modal dialog:

```text
{{SYSTEM_PROMPT_BLOCK}}
{{SKILLS_BLOCK}}
[Council Post-Verdict Implementation Handoff]
The user has concluded a Council session and selected the solution below for implementation in workspace: {{workspace_path}}.

[Original Shared Brief]
{{brief}}

[Accepted Solution]
{{accepted_response_text}}

[User Verdict Notes]
{{verdict_notes_or_none}}

[Execution Rules]
- Implement only what is described in the Accepted Solution and User Verdict Notes.
- Keep changes minimal, modular, and localized to the relevant files.
- Run the relevant syntax checks or unit tests after editing and report exact results.
- Do not modify unrelated files or push/deploy changes.
```

---

## Runtime round-gate & completion rules

### 1. Pre-start validation gate

Clicking **Start session** is blocked with an inline validation message until:
1. `brief.strip()` is non-empty.
2. Active lineup satisfies format minimums:
   - `Cooperation`: `>= 2` seats selected.
   - `Team competition`: `>= 1` seat on `Team A` and `>= 1` seat on `Team B`.
   - `Death match`: exactly `2` seats selected.
3. All selected `api` seats pass secret preflight (`api_key_env` or
   `secret-tool` lookup). Missing keys are flagged inline so the user can either
   supply the key, swap the seat to `manual`, or uncheck it before any metered
   call fires.
4. If any selected `cli` seat uses `workspace_mode == "readonly"`, `workspace_path`
   exists and is a readable directory.

### 2. Per-seat state machine (within a round)

Each active seat in Round `k` transitions through:
- `pending` → `running` (automated `ollama` / `api` / `cli`) or
  `awaiting_manual` (for `manual` seats)
- `running` / `awaiting_manual` → `done` (non-empty response captured) |
  `error` (timeout, HTTP/exit non-zero, empty response) |
  `skipped` (user clicks **Skip seat for this round**).
- `error` / `skipped` → `running` / `awaiting_manual` if the user clicks **Retry**
  before advancing the round.

### 3. Round transition & minimum surviving thresholds

- **Normal completion:** The **Advance to Round `k+1`** (or **Proceed to Verdict**)
  button becomes active automatically once every seat in Round `k` is `done`.
- **Degraded completion (Advance with available seats):** Allowed when at least
  one seat is `error` or `skipped`, **no** seat is currently `running`, and the
  surviving `done` seats meet the minimum threshold for the next stage:

| Format | R1 → R2 minimum surviving | R2 → R3 / Verdict minimum surviving | Fallback when below threshold |
| --- | --- | --- | --- |
| **Cooperation** | `>= 2` `done` seats | `>= 1` `done` seat | Show warning banner; allow **Proceed straight to Verdict** with available Round 1 output or **Abort & Save**. |
| **Team competition** | `>= 1` `done` seat on `Team A` AND `>= 1` on `Team B` | `>= 1` `done` seat on either team | Show warning banner; allow **Proceed to Verdict** or **Abort & Save**. |
| **Death match** | Both duelists (`2` `done` seats) | `>= 1` `done` rebuttal (or skip to Verdict if 1 dropped) | If 1 duelist failed R1, cannot run blind rebuttal; offer **Retry failed duelist** or **Proceed to Verdict / Abort**. |

- **Round immutability:** Once Round `k+1` starts, Round `k` responses and
  artifacts freeze so all peers review an identical snapshot.
- **Timeouts & cancellation:** Automated workers enforce `seat.timeout_seconds`
  (terminating hung `cli` subprocesses cleanly via `terminate()` → `kill()`).
  Closing The Council window mid-run cancels active worker events/subprocesses
  and prompts to **Save aborted session** or **Discard** if any round output
  exists.

### 4. Blind-lock invariants

When `blind_review == true`:
1. At session start, `council_engine.py` shuffles the active participant list
   using `secrets.SystemRandom().shuffle(...)` and assigns `Seat 1..N` (or
   `Team A · Seat 1..`, `Team B · Seat 1..` in `Team competition`, or
   `Duelist 1` / `Duelist 2` in `Death match`, referred to as `Opponent` in each
   other's R2 prompt).
2. **Prompt isolation:** `seat.id`, `seat.name`, `seat.model`, and
   `seat.provider` must **never** appear in Round 2 or Round 3 prompt payloads
   sent to any seat (automated or copied for manual seats). Unit tests must
   assert this explicitly.
3. **UI masking:**
   - Automated seat round cards display only the blind alias (`Seat 2 · Running…`,
     `Seat 2 · Done`) until the verdict is cast.
   - **Manual handoff exception (usability):** Because the user must paste the
     prompt into the right external web tab (e.g. ChatGPT vs. Claude), manual
     handoff cards show a narrow header **"Handoff target: Claude (Web)"** on
     the Copy/Paste card itself, while keeping *all peer responses* shown in R2
     and the Verdict screen strictly anonymized under `Seat 1..N`. In the
     **Verdict** screen, all candidates are re-ordered by blind alias (`Seat 1`,
     `Seat 2`, …) with target names completely hidden.
4. **One-way Reveal:** Clicking **Cast verdict & reveal** locks the verdict,
   renders the mapping (`Seat 1 → DeepSeek R1 · deepseek-r1:latest · [skills]`),
   writes the `.json` and `.md` archives atomically, and updates the Leaderboard.

---

## Module layout

Keep dependencies minimal (Python 3 stdlib `tomllib`, `urllib.request`,
`subprocess`, `json`, `threading`, `secrets`, `hashlib` + existing GTK 3 +
optional `/usr/bin/secret-tool`):

- `components/ribbon/council_config.py` — `config.toml` parser/serializer,
  round-trip `tomllib` validation, atomic save, `SKILL.md` discovery & size
  warnings, and env/`secret-tool` key resolver.
- `components/ribbon/council_engine.py` — Session state machine, blind alias
  shuffler, verbatim prompt template assembler, async worker pool, transport
  adapters (`manual`, `ollama`, `api`, `cli`), and `.json`/`.md` archive +
  leaderboard aggregator.
- `components/ribbon/council.py` — GTK 3 UI: planner view (format, seats/teams,
  per-session skill popovers, cost/privacy badges), **Seats & Skills** editor
  dialog, step-gated round runner cards, blind verdict & reveal screen, and
  **Leaderboard** view.
- `components/ribbon/test_council.py` — Unit tests covering TOML round-trip &
  malformed-file safety, skill discovery, secret resolution order, blind prompt
  leak prevention, round-gate transitions, archive round-trip, and leaderboard
  aggregation (mocked HTTP/CLI, zero live network calls).

---

## Stage completion checklists

### Milestone 1 — Config schema, skill discovery, and GTK seat/skill editor

**Deliverables:** `components/ribbon/council_config.py`, updated planner &
**Seats & Skills** editor in `components/ribbon/council.py`, initial unit tests
in `components/ribbon/test_council.py`, and registering `components/ribbon` in
`scripts/check.sh`.

**Acceptance checklist:**
- [ ] First run creates `~/.config/kawiilwm/council/config.toml` seeded with the
  9 default seats matching the existing prototype; re-running preserves edits.
- [ ] Hand-editing `config.toml` with invalid TOML syntax surfaces a clear
  line/column error in the UI and **never** overwrites the user's file.
- [ ] Saving edits from the GTK **Seats & Skills** editor passes `tomllib.loads()`
  round-trip validation and writes atomically via `os.replace()`.
- [ ] Skills under `~/.config/kawiilwm/council/skills` and `~/.agents/skills`
  (`*/SKILL.md` and `*.md`) are discovered with `name` and `description`;
  duplicate IDs follow first-root precedence with a warning badge.
- [ ] Planner shows each seat's `access_label`, default skills, and a per-session
  skill override popover; combined skills `> 16 KiB` show a warning badge.
- [ ] Local **Preview session** continues to work and displays format, lineup,
  per-seat active skills, and round stages without making any network/CLI calls.

**Verification commands:**
```bash
python3 -B -m py_compile components/ribbon/council_config.py components/ribbon/council.py
python3 -B -m unittest discover -s components/ribbon -v
./scripts/check.sh
```
Launch `python3 -B components/ribbon/shell.py` (or a standalone `Council()`
runner) to visually verify the planner and **Seats & Skills** dialog under
[ribbon.css](../../components/ribbon/ribbon.css).

**Stage exit / rollback:** All Milestone 1 unit tests and `./scripts/check.sh`
pass; no live Hyprland, Waybar, or fallback session files modified (historical
Niri work under `prototypes/niri-reference/` untouched). Rollback by
`rm -rf ~/.config/kawiilwm/council` and reverting `components/ribbon/` and
`scripts/check.sh`.

---

### Milestone 2 — Hybrid round runner, manual handoff, Ollama & CLI (read-only), blind review

**Deliverables:** `components/ribbon/council_engine.py` (state machine, blind
shuffler, prompt templates, `manual` + `ollama` + read-only `cli` adapters),
step-gated round UI + blind verdict/reveal view in `components/ribbon/council.py`,
expanded `components/ribbon/test_council.py`.

**Acceptance checklist:**
- [ ] Starting a session validates brief, format lineup rules, and workspace
  path before running Round 1.
- [ ] Automated seats (`ollama`, `cli`) run concurrently on worker threads
  without freezing the GTK main loop; UI shows `Running…`, `Done`, `Error`
  (with **Retry** / **Skip**), and enforces `timeout_seconds`.
- [ ] Manual seats (`manual`) render **Copy prompt** + **Paste response** cards
  with one-click clipboard copy of the exact Round `k` prompt (including active
  skills and anonymized peer context).
- [ ] **Blind-lock check:** Inspecting Round 2/3 prompts (both programmatic and
  copied manual prompts) and Verdict cards confirms zero real seat names, model
  names, or provider strings appear prior to verdict reveal.
- [ ] CLI seats execute with `workspace_mode = "readonly"` (`opencode run "{prompt}"`
  and `droid exec "{prompt}"` read-only defaults) and never mutate files during
  Rounds 1–3; `skill_delivery` supports both `"prompt"` and `"flag"`.
- [ ] All three formats (`Cooperation`, `Team competition`, `Death match`) enforce
  their round-gate surviving minimums and allow advancing cleanly when a seat is
  skipped.
- [ ] Casting a verdict unlocks the one-way **Reveal** showing `alias → seat → model → skills`.

**Verification commands:**
```bash
python3 -B -m py_compile components/ribbon/council_engine.py components/ribbon/council.py
python3 -B -m unittest discover -s components/ribbon -v
./scripts/check.sh
```
Run a live smoke session with one local Ollama seat (if running) + one Manual
seat through all 3 rounds and verify reveal accuracy.

**Stage exit / rollback:** All unit tests (including blind-leak assertions and
mocked Ollama/CLI/manual state transitions) and `./scripts/check.sh` pass;
window closes cleanly without orphaned background threads or subprocesses.

---

### Milestone 3 — API adapters, secret lookup, local archive & blind leaderboard

**Deliverables:** `gemini` (native & OpenAI-compatible endpoint), `openai_compat`,
and `anthropic` HTTP adapters via stdlib `urllib.request`, env + `secret-tool`
resolution in `council_config.py`, `.json`/`.md` session archiver and leaderboard
aggregator in `council_engine.py`, **History / Leaderboard** view in `council.py`.

**Acceptance checklist:**
- [ ] API key resolution strictly follows `env → secret-tool → Missing key preflight`
  with setup hint; keys never appear in logs, UI labels, prompts, or archives.
- [ ] Metered/free-tier API calls never fire on startup, config edit, or preview
  — only after explicit session start / round advance.
- [ ] Completing (or explicitly saving an aborted) session writes valid
  `schema_version = 1` JSON and readable Markdown folio files atomically to
  `archive_dir`.
- [ ] Corrupt or partial JSON files in `archive_dir` are skipped gracefully with
  a count notice rather than breaking the Leaderboard view.
- [ ] Leaderboard calculates `(wins + 0.5 * ties) / eligible_sessions`, excludes
  non-blind and aborted sessions from win-rate denominators, supports grouping by
  `Seat + Model`, `Skill set`, and `Format`, and flags `eligible_sessions < 5`
  as `low sample`.

**Verification commands:**
```bash
python3 -B -m unittest discover -s components/ribbon -v
./scripts/check.sh
```
Verify archive output files under a temporary `XDG_DATA_HOME` test directory and
inspect the generated `.md` folio for formatting and secret absence.

**Stage exit / rollback:** Full unit suite and `./scripts/check.sh` pass
including secret resolution order, mocked HTTP error handling (401/429/timeout),
archive round-trip, and leaderboard math.

---

### Milestone 4 (optional) — Post-verdict CLI apply handoff

**Deliverables:** Explicit post-verdict **Apply with winning CLI seat** modal
confirmation + workspace execution log capture (`post_verdict_apply` field in
archive JSON).

**Acceptance checklist:**
- [ ] Action is disabled/hidden until a verdict is cast, identities are
  revealed, and the winning seat (or user-picked implementer) is `kind = "cli"`.
- [ ] Clicking **Apply winning plan** opens a confirmation modal displaying the
  exact workspace directory, write-enabled command to execute, and prompt
  summary; **Cancel** is focused by default and **Escape** dismisses without
  executing.
- [ ] Execution result (`exit_code`, command invoked) is recorded in the
  session's `post_verdict_apply` archive block.

**Verification commands:**
```bash
python3 -B -m unittest discover -s components/ribbon -v
./scripts/check.sh
```

---

## Safety & rollback

- No live Hyprland dotfiles, display managers, Waybar configs, or working fallback
  sessions are modified by any milestone in this plan; historical Niri work in
  `prototypes/niri-reference/` and prior experiments in `prototypes/` stay untouched.
- All user configuration lives under `~/.config/kawiilwm/council/` and session
  archives under `~/.local/share/kawiilwm/council/`; removing those directories
  restores a clean state.
- Metered API calls and CLI executions never run automatically on window open or
  preview — only on explicit user action.
