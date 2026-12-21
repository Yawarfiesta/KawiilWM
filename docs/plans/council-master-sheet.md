# Popol Nah — Gap audit & stepwise prompting master sheet

**Written:** 17 December 2026 · **Companion to:** [council.md](council.md) (the
implemented spec) · **Scope:** `components/ribbon/council*.py`

Use this sheet in three ways:

1. **Part A** lists what Popol Nah lacks today, with evidence.
2. **Parts B–D** define agent roles, the skill library, and how to assign roles
   to seats. Use them before each session.
3. **Part E** is a sequence of prompts you can paste into an agent. Each one
   closes a gap and has acceptance checks. Run them in order. Each step should
   be one focused commit.

---

## Part A — Gap audit (state on 17 Dec 2026)

Baseline: `python3 -B -m unittest discover -s components/ribbon` → 23 tests, OK.
The engine (blind aliases, round gates, Aj Pop judge, archive, leaderboard) is
in place. What is missing is mostly at the edges: how the Council is launched,
how it reaches its backends, how roles are assigned, and how output is shown.

### A1. Wiring gaps

| # | Gap | Evidence | Impact |
|---|-----|----------|--------|
| W1 | **Read-only is enforced only by the prompt.** `workspace_mode = "readonly"` runs the CLI in the real workspace (`council_engine.py:1678`). The only safeguard is the `[Workspace Grounding — Read-Only]` text. | `call_cli` uses `cwd = workspace_path`, with no sandbox and no per-CLI flags. | An OpenCode or Droid seat that ignores the prompt can change the repo during a blind round. **Fix this first.** |
| W2 | **A stale Ollama seat.** `deepseek-r1-local` points at `deepseek-r1:latest`, which is not installed. Installed models: `gemma4:12b`, `qwen3:4b`, `gemma4:31b-cloud`, `kimi-k3.1-pro:cloud`, `glm-5.3-flash:cloud`. | `curl :11434/api/tags` | The seat fails on its first round. The editor has no model picker or probe. |
| W3 | **Installed agent CLIs have no seats.** `claude`, `codex`, and `gemini` are on `PATH`. Claude runs only as a *manual web* seat. | `command -v` | Copy and paste is used where a headless, sandboxed run would work. |
| W4 | **No council skills exist.** `~/.config/kawiilwm/council/skills/` does not exist. `~/.agents/skills` holds only frontend and TUI skills. | `ls` | The planner lists skills, but none of them define a role. Asymmetric sessions are impossible in practice. |
| W5 | **No role abstraction.** A seat has `system_prompt` + `default_skills`, but no *session role* (Chair, Red Team, Verifier…). The Chair is picked by `default_chair_alias`. | `council_engine.py:979` | Roles must be rebuilt by hand for each seat and cannot be compared on the leaderboard. |
| W6 | **The ribbon dock is the only launcher.** `council.py` has `__main__`, but there is no Hyprland bind, `.desktop` entry, or `kawiilwm-council` wrapper. | `grep` of `hyprland.lua` | It is hard to reach from the keyboard or from other tools. |
| W7 | **No headless or IPC mode.** A session cannot be started from a terminal, a Waybar action, or another agent, and nothing returns JSON. | No `argparse` or `sys.argv` | Claude Code and other agents cannot convene the Council themselves. |
| W8 | **No streaming.** Ollama runs with `"stream": False`. API and CLI output are collected only at exit. | `council_engine.py:1476` | Reasoning models look hung for minutes. |
| W9 | **No round-complete notification.** There is no `notify-send` or urgency hint. | — | You have to keep the window open and watch it. |
| W10 | **API and Ollama seats cannot see the workspace.** Only CLI seats can ground their claims. | `WORKSPACE_NOTE` only for `cli` | Peer review is uneven, because some seats have evidence and others guess. |
| W11 | **No cost or token accounting.** `access_label` is only a text badge. | — | No per-session spend, and no leaderboard axis for "quality per token". |
| W12 | **No session has been archived yet.** `~/.local/share/kawiilwm/council/sessions/` does not exist. | `ls` | The archive and leaderboard paths have never run against real data. |
| W13 | **No GUI smoke test.** The 23 tests cover only the engine and config. Unlike the SDDM preview, there is no offscreen `Council()` build test. | `test_council.py` | Changes to the UI can break without a failing test. |

### A2. GUI gaps ("pazzazz")

| # | Gap | Notes |
|---|-----|-------|
| G1 | **Responses show as plain text.** Responses are raw `Gtk.TextView` text. Headings, code fences, and lists are not rendered. | Add a small Markdown→Pango renderer. It needs headings, bold, code, and lists; use stdlib only. |
| G2 | **No live progress.** No spinner, elapsed timer, or streamed tokens on the seat cards. | Depends on W8. |
| G3 | **No visual arc of the session.** There is no round timeline (R1 → R2 → R3 → Judge → Reveal). | Show the rounds as a horizontal glyph band (Maya day-sign tiles) that lights up as each round completes. |
| G4 | **The reveal has no drama.** The reveal is a static mapping. | Turn each card over with a `Gtk.Revealer` crossfade (alias → seat, model, skills, role). |
| G5 | **Plain leaderboard.** The leaderboard is a table. | Add win-rate bars, a "low sample" ghosting, and role and skill-set facets. |
| G6 | **No agreement view.** R2 critiques are not cross-referenced. | Show a seat×seat agreement/critique heat-grid parsed from the `## Critiques by Seat` sections. |
| G7 | **Little theming.** `ribbon.css` has about 20 Council rules. | Add an obsidian and jade palette, seat-kind color accents, and a Popol Nah header mark. |
| G8 | **Keyboard flow.** | Add `Ctrl+Enter` to advance the round, `Ctrl+Shift+C` to copy the manual prompt, and `Ctrl+V` focus to paste the response. |

---

## Part B — Agentic role taxonomy

A **role** is what a seat does in one session. A **seat** is the model or tool
that plays it. A role is made of three parts:

- a mandate, injected as `[Seat Mandate]`
- a skill bundle, injected as `[Active Skills]`
- a permission ceiling

The roles below are the canonical set. Keep their IDs stable, because the
leaderboard groups results by them.

| Role ID | Name (Maya flavor) | Mandate (one line) | Inputs | Output contract | Best seat kinds | Permission ceiling |
|---|---|---|---|---|---|---|
| `proposer` | Aj Tz'ib (scribe-author) | Produce the strongest concrete solution | Brief (+ workspace) | Recommendation / Rationale / Risks | any | read-only |
| `architect` | Aj Nab'e (first builder) | Optimize for structure, interfaces, long-term change | Brief + repo map | Design, module boundaries, migration path | cli (grounded), strong API | read-only |
| `red-team` | Aj Kab'raqan (shaker) | Break the proposals: find failure modes, security issues, wrong assumptions | Anonymized peer packets | Ranked defects with severity + repro | any, ideally a different vendor than the proposers | read-only |
| `verifier` | Aj Ilol (seer) | Check every factual or codebase claim against the workspace | Peer packets + workspace | Claim → verified / refuted / unverifiable, with file:line | **cli only** | read-only, sandboxed |
| `minimalist` | Aj Ch'utin (small one) | Find the smallest change that solves the brief | Brief + proposals | Diff-sized plan, what to cut | any, cheap/local is fine | read-only |
| `chair` | Aj Pop' Nah (house head) | Merge proposals into one consensus answer | All R2 packets | Consensus / Unresolved trade-offs / Contributions | strong API or cli | read-only |
| `judge` | **Aj Pop** | Score the anonymized transcripts blind and recommend a verdict | Full blind transcript | Scores per alias + recommendation | strongest available model, **not** a competing seat | none (no tools) |
| `implementer` | Aj Meb'il (maker) | Apply the winning plan after the verdict | Accepted solution + notes | Edits + test output | cli only | write, **only after confirmation** (M4) |
| `scribe` | Aj Tz'ib'ab' | Write the session folio, ADR, or commit text | Final archive | Markdown ADR / changelog | cheap local | none |

### Role rules

1. Each seat has **one role per session**. Two seats may share a role, for
   example two proposers.
2. Run `verifier` and `implementer` only on `cli` seats with a real sandbox
   (W1). They are useless without workspace access.
3. `judge` must never also be a contestant in the same session. Enforce this in
   `validate_session_start`.
4. Prefer a different vendor for `red-team` than for most of the proposers.
   This reduces shared blind spots.
5. Blind mode hides roles until reveal, just like identities. A role name
   reveals what a seat is trying to do, so peers would discount it.

---

## Part C — Skill library plan

Each skill is a directory `~/.config/kawiilwm/council/skills/<id>/SKILL.md`
that follows the contract in `council.md` §2. Keep each skill under about 4 KiB
so a role bundle stays under the 16 KiB warning.

### C1. SKILL.md template

```markdown
---
name: <Human name>
description: <one line: when this lens applies>
---
# <Human name>

## Lens
<What to look for. 3–6 bullets.>

## Method
1. <step>
2. <step>

## Output additions
- <extra section or field this skill requires in the response>

## Do not
- <anti-patterns, e.g. "do not restate the brief">
```

### C2. Skills to author

| Skill ID | Used by roles | Purpose |
|---|---|---|
| `council-evidence` | verifier, proposer, architect | Cite `path:line` evidence, mark unverified claims, and do not invent APIs |
| `council-threat-model` | red-team | STRIDE-lite pass, attacker inputs, secrets handling, privilege boundaries |
| `council-failure-modes` | red-team, minimalist | Edge cases, rollback, partial failure, and concurrency |
| `council-architecture` | architect, chair | Module boundaries, data contracts, and migration/rollback paths |
| `council-minimal-diff` | minimalist, implementer | Smallest viable change, what to defer, and test plan |
| `council-synthesis` | chair | Merge without averaging, keep the dissent visible, and attribute ideas by blind alias |
| `council-judging-rubric` | judge | Fixed 5-criterion rubric (correctness, evidence, completeness, risk handling, clarity), 1–5 each, with a justification per score |
| `kawiilwm-house-rules` | all, on KawiilWM briefs | The repo's AGENTS.md rules, compressed: no live dotfile edits, Conventional Commits, `./scripts/check.sh`, backups before changing the session or display manager |
| `chaacux-desktop` | architect, verifier | Hyprland Lua config, Waybar JSON, and GTK3 ribbon conventions |

### C3. Role → default skill bundles

| Role | Skills (in order) |
|---|---|
| proposer | `council-evidence` (+ domain skill) |
| architect | `council-architecture`, `council-evidence` |
| red-team | `council-threat-model`, `council-failure-modes` |
| verifier | `council-evidence` |
| minimalist | `council-minimal-diff`, `council-failure-modes` |
| chair | `council-synthesis`, `council-architecture` |
| judge | `council-judging-rubric` |
| implementer | `council-minimal-diff`, `kawiilwm-house-rules` |
| scribe | — |

---

## Part D — Role assignment decision sheet

Answer these questions before you press **Start session**.

1. **What kind of question is the brief?**
   - Choosing between options → *Death match* with 2 proposers and Aj Pop as judge.
   - Designing something new → *Cooperation*: architect + proposer + red-team + verifier, then chair.
   - Reviewing an existing plan or PR → *Team competition*: Team A defends (architect, proposer); Team B attacks (red-team, minimalist).
2. **Does the answer depend on the repo?** If yes, include at least one
   `verifier` on a sandboxed CLI seat. Otherwise the claims cannot be checked.
3. **Cost ceiling?** Fill red-team and minimalist from local Ollama or free tiers.
   Save metered seats for proposer, chair, and judge.
4. **Vendor diversity:** have no more than half the contestants from one vendor.
   Keep the judge's vendor out of the contestant pool when possible.
5. **Seats per role, by budget:**

| Budget | Lineup |
|---|---|
| Local only | `qwen3:4b` minimalist · `gemma4:12b` red-team · `gemma4:31b-cloud` proposer · chair = proposer seat |
| Mixed | Codex CLI verifier · Gemini API architect · Ollama red-team · Claude CLI chair · Aj Pop = a seat not competing |
| Full | Add ChatGPT/Antigravity web proposers as manual seats; Aj Pop = the strongest model that is not competing |

---

## Part E — Stepwise prompting master sheet

**How to use this part.** Paste one step's prompt into Claude Code, or into
another CLI agent, from `~/Projects/KawiilWM`. Each prompt is self-contained.
Every step ends with:

- `python3 -B -m unittest discover -s components/ribbon -v`
- `./scripts/check.sh`
- one focused Conventional Commit

Do not start step N+1 until step N's checks pass.

> **Shared preamble.** Prepend this to every prompt below:
>
> ```text
> You are working in ~/Projects/KawiilWM on the Popol Nah Council
> (components/ribbon/council.py, council_engine.py, council_config.py,
> test_council.py; spec in docs/plans/council.md; this sheet in
> docs/plans/council-master-sheet.md). Follow AGENTS.md. Use the Python stdlib
> and GTK3 only. Do not edit live dotfiles under ~/.config except the Council's
> own config through its documented code paths. Do not modify prototypes/. Add
> or extend tests in test_council.py, with no live network or LLM calls (mock
> them). Finish by running the unit tests and ./scripts/check.sh, then report
> exactly what ran and the results.
> ```

---

### Phase 1 — Safety & correctness of wiring

#### Step 1 · Real read-only sandbox for CLI seats (W1)

```text
Goal: make workspace_mode="readonly" enforceable, not advisory.
1. In council_engine.call_cli, when workspace_mode == "readonly" and
   write_enabled is False, wrap argv with bubblewrap if /usr/bin/bwrap exists:
   --ro-bind / /, --dev /dev, --proc /proc, --tmpfs /tmp, a writable tmpfs for
   $HOME/.cache, and the CLI's own state dirs (discover them by testing each
   CLI); --ro-bind the workspace; --chdir to the workspace; keep the network.
2. Add an optional seat field `sandbox = "bwrap" | "none" | "auto"` (default
   "auto") to council_config: schema, validation, serializer, the editor's CLI
   tab, and docs/plans/council.md's field table.
3. If bwrap is missing and sandbox != "none", fail preflight with a clear
   message instead of silently running unsandboxed.
4. Tests: argv wrapping for each mode; preflight fails without bwrap; the
   write_enabled path (M4 apply) is never wrapped read-only.
Acceptance: a CLI seat running `touch probe` in readonly mode fails, and the
workspace is unchanged. Show this with a manual run using `sh -c` as the
"CLI".
Commit: fix(council): sandbox read-only CLI seats with bubblewrap
```

#### Step 2 · Seat health probe & Ollama model picker (W2)

```text
Goal: the editor and planner show whether each seat can actually run.
1. council_engine: add probe_seat(seat) -> (status, detail). For ollama, GET
   /api/tags and check the model exists. For cli, use shutil.which on argv[0].
   For api, run secret preflight (no network call). For manual, always "ready".
   The probe makes no metered calls.
2. Seats & Skills editor: for ollama seats, add a model combo filled from
   /api/tags plus a "Refresh" button.
3. Planner: add a status dot per seat (ready / missing model / missing binary /
   missing key) and a tooltip with the detail.
4. Do not change ~/.config/kawiilwm/council/config.toml automatically. Report
   that deepseek-r1-local points at a missing model, and leave it to the user.
Tests: probe_seat for each kind, with mocked HTTP and which().
Commit: feat(council): probe seat readiness and pick Ollama models
```

#### Step 3 · Headless CLI agent seats: Claude, Codex, Gemini (W3)

```text
Goal: add first-class read-only seat presets for installed agent CLIs.
1. First run `claude --help`, `codex exec --help`, and `gemini --help`, and
   record the exact flags for: non-interactive prompt, read-only/plan mode, and
   plain-text output. Do not guess flags. Quote the help lines in your report.
2. Add presets (not seeded into an existing config) that the editor's
   "Add seat" can choose from: claude-cli, codex-cli, gemini-cli, each with
   workspace_mode="readonly", sandbox="auto", and the verified flags.
3. Keep the claude-web manual seat; presets are additive.
Tests: preset argv templates build correctly, including {prompt} substitution
and stdin fallback.
Commit: feat(council): add Claude, Codex and Gemini CLI seat presets
```

---

### Phase 2 — Roles & skills

#### Step 4 · Author the council skill library (W4)

```text
Goal: create the skills in docs/plans/council-master-sheet.md Part C2.
1. Put the canonical copies in the repo at components/ribbon/council_skills/<id>/SKILL.md,
   following the C1 template, each under 4 KiB.
2. Add an "Install bundled skills" button to the Skills tab. It copies any
   missing skills into ~/.config/kawiilwm/council/skills/, never overwrites
   existing files, and reports what it copied.
3. Do not write to ~/.config during tests; use a temp dir.
Tests: every bundled skill parses with parse_skill_markdown, has name and
description, and is < 4096 bytes; the install step does not overwrite.
Commit: feat(council): bundle role skills with a safe installer
```

#### Step 5 · First-class roles (W5)

```text
Goal: add session roles, separate from seats (Part B).
1. council_config: add an optional [[roles]] table: id, name, mandate,
   skills (list), max_permission ("none" | "readonly" | "write"), seat_kinds
   (allowed list). Seed the 9 canonical roles from Part B as built-in defaults
   when [[roles]] is absent; user entries override by id. Bump the schema to
   version = 2. Keep version 1 loadable (migrate in memory, and save as v2 only
   when the user saves).
2. Planner: add a role combo per selected seat. The defaults come from seat
   kind (cli → verifier when the brief mentions the repo, otherwise proposer).
3. council_engine: the prompt assembly order is role mandate → seat
   system_prompt → role skills ∪ session skill overrides (deduplicated, role
   skills first). Add `role` to Participant and to the archive (schema_version
   2, still reading v1). Keep the role hidden until reveal, as in blind rules.
4. validate_session_start: reject a judge seat that is also a contestant;
   reject verifier or implementer on non-cli seats; warn if the red-team vendor
   matches the majority of the proposers.
5. Use the role mandate to select the chair instead of default_chair_alias when
   a chair role is present.
Tests: v1→v2 migration round-trip; prompt ordering; role absent from R2/R3
prompts in blind mode (extend the blind-leak tests); validation rules.
Commit: feat(council): add session roles with skill bundles
```

#### Step 6 · Role-aware leaderboard

```text
Goal: the leaderboard can group by role and by role+seat.
Extend aggregate_leaderboard with group_by "role" and "role+seat"; treat v1
archives as role "(none)". Add a facet selector to the UI.
Tests: aggregation across mixed v1/v2 archives.
Commit: feat(council): group leaderboard by role
```

---

### Phase 3 — Reach & integration

#### Step 7 · Launcher, keybind, desktop entry (W6)

```text
Goal: open Popol Nah without the ribbon.
1. Add scripts/kawiilwm-council (POSIX sh) that runs
   `python3 -B components/ribbon/council.py "$@"` from the repo root.
2. Add a .desktop file under config/ (do not install it), plus a proposed
   Hyprland bind in config/hyprland/hyprland.lua next to the existing launcher
   binds. Match the surrounding style. Document it in config/hyprland/README.md.
3. Do NOT copy anything into ~/.config/hypr or ~/.local/share/applications.
   List the exact install commands for the user to run.
Commit: feat(council): add standalone launcher and Hyprland bind
```

#### Step 8 · Headless mode & JSON output (W7)

```text
Goal: other agents and scripts can convene the Council.
1. Add council_cli.py with argparse: `run --brief TEXT|--brief-file PATH
   --format F --seat ID[:ROLE]... --judge ID --workspace PATH --json`.
   Only automated seats are allowed; error if a manual seat is selected.
2. It runs all rounds and Aj Pop, and prints the judge recommendation. It never
   casts the verdict and never reveals identities: it writes a "pending verdict"
   archive. The GUI's Archive/Leaderboard page lists pending sessions so you can
   cast the verdict and reveal later.
3. --json prints {session_id, archive_path, judge_recommendation, aliases}
   only (no identities).
Tests: end-to-end with mocked transports; a manual seat is rejected; the
output contains no seat names.
Commit: feat(council): add headless run mode with pending verdicts
```

#### Step 9 · Notifications (W9)

```text
Goal: show a desktop notification (notify-send, if present) when a round
completes, when a seat errors, and when the judge is ready. Clicking the
notification focuses the window. Notifications use blind aliases only.
Commit: feat(council): notify on round and judge completion
```

#### Step 10 · Workspace context packs for non-CLI seats (W10)

```text
Goal: API and Ollama seats can see the same evidence.
1. Planner: add an "Attach context" picker for files and globs under the
   workspace. Build a [Workspace Excerpts] block with path headers and line
   numbers, with a size cap and a visible byte count.
2. The block is identical for all seats in a round (fairness), is included in
   prompt_sha256, and its file list is recorded in the archive.
Tests: block determinism, size cap, and the archive field.
Commit: feat(council): attach workspace context to every seat
```

---

### Phase 4 — Live feel

#### Step 11 · Streaming transports (W8, G2)

```text
Goal: stream partial output into seat cards.
1. Ollama: stream=True, NDJSON lines. openai_compat/anthropic/gemini: SSE where
   supported, falling back to non-streaming. CLI: read stdout incrementally.
2. Add an on_chunk(alias, text) callback, delivered via GLib.idle_add, with a
   ~10 Hz throttle.
3. Cards show a spinner, an elapsed mm:ss timer, and a live tail of the text.
   In blind mode the stream is visible only on that seat's own card (it is
   still anonymized).
4. Timeouts and cancellation still work mid-stream.
Tests: chunk assembly for each transport, using recorded fixture bytes.
Commit: feat(council): stream seat output live
```

#### Step 12 · Token & cost ledger (W11)

```text
Goal: record usage per entry.
Capture the usage fields each API returns (Ollama eval_count, OpenAI usage,
Anthropic usage, Gemini usageMetadata). Add optional per-seat prices
`price_in_per_mtok` / `price_out_per_mtok` in config. Show a session total in
the runner footer and add a "tokens per win" leaderboard column. Show unknown
values as "—", never 0.
Commit: feat(council): track tokens and estimated cost
```

---

### Phase 5 — GUI pazzazz

Before steps 13–17, load the `frontend-design` skill. Each step must include a
screenshot from a nested Hyprland session, or from an offscreen render, as
AGENTS.md requires.

#### Step 13 · Offscreen GUI smoke test (W13) — do this first in Phase 5

```text
Goal: build Council() headlessly, like the SDDM preview test does for QML.
Use GDK_BACKEND=broadway or Xvfb if available; otherwise skip with a clear
reason. Instantiate the window, switch every Stack page, open and
close SeatsSkillsDialog, and render a fake session through all rounds using a
mocked runner. Add a script that saves PNG snapshots of each page to
/tmp for review.
Commit: test(council): add offscreen GUI smoke test and snapshots
```

#### Step 14 · Markdown rendering (G1)

```text
Goal: render responses as rich text in a GtkTextView with tags. Support
#/##/### headings, **bold**, *italic*, `code`, fenced code blocks (monospace,
shaded), bullet and numbered lists, and > quotes. Use stdlib only. Add a
"Raw" toggle per card. The text stays selectable and copyable as the original
Markdown.
Tests: tokenizer → tag-span unit tests.
Commit: feat(council): render responses as Markdown
```

#### Step 15 · Popol Nah visual identity (G3, G7)

```text
Goal: a distinct council-house look.
1. A header band with a session timeline: R1 · R2 · R3 · Aj Pop · Reveal as
   glyph tiles (pending: hollow, running: pulsing jade, done: filled, error:
   ochre). Use invented glyphs only, labelled as invented in a comment and in
   the README, per AGENTS.md.
2. Seat-kind accents: local (jade), API (turquoise), CLI (obsidian/amber),
   manual (bone). Define them as ribbon.css variables and reuse the existing
   ribbon palette where one exists.
3. Respect GTK reduced-motion: no pulsing if gtk-enable-animations is false.
Commit: feat(council): add Popol Nah timeline and seat accents
```

#### Step 16 · Reveal ceremony & agreement grid (G4, G6)

```text
Goal: make the verdict moment readable and memorable.
1. On "Cast verdict & reveal", flip each candidate card in sequence with a
   Gtk.Revealer crossfade (~250 ms apart): alias → name · model · role · skills.
   The winner gets a jade ring.
2. Add an agreement grid: parse each R2 "## Critiques by Seat" section into
   (critic, target, stance in {agree, mixed, critical}) with a simple keyword
   heuristic, shown as a seat×seat colored grid. Label it "heuristic".
Tests: the critique parser on fixture texts.
Commit: feat(council): add reveal ceremony and agreement grid
```

#### Step 17 · Leaderboard visuals & keyboard flow (G5, G8)

```text
Goal: show win rates as horizontal bars (Cairo drawing area), ghost
low-sample rows, and add facet chips (seat+model / role / skill set /
format). Add the accelerators Ctrl+Enter (advance/proceed), Ctrl+Shift+C
(copy the focused manual prompt), Ctrl+Shift+V (paste into the focused manual
card), and Esc (close dialogs). List them in components/cheatsheet if a
Council section fits there.
Commit: feat(council): chart leaderboard and add keyboard shortcuts
```

---

### Phase 6 — Shakedown

#### Step 18 · First real sessions (W12)

This step is done by you, not an agent. It needs real keys and costs money.

1. Local-only Cooperation session on a small KawiilWM brief. Confirm that
   `sessions/*.json` and `*.md` are written.
2. Mixed Death match with Aj Pop. Override the judge once to exercise that path.
3. Team competition with a verifier CLI seat. Confirm the sandbox blocks writes.
4. Record what you observed under "Shakedown log" in `council.md`, and
   tick the remaining Milestone checkboxes there.

---

## Part F — Theme: the Council of the Dead (Xibalba)

**Status:** Design proposal, 17 December 2026. This is a visual theme for the
UI. It does not change the engine.

### F1. Concept

In the current theme, Popol Nah is a council of the living. In the alternative
theme, **the seats are ancestors**. Aj Pop and the user are the living, and
they call up the dead to advise them. Each round is one of the **trial houses
of Xibalba** from the Popol Vuh. The reveal is the moment the ancestors' faces
appear in the **vision serpent**. The leaderboard is an **ancestral orchard**,
like the ancestors growing as fruit trees on the sides of Pakal's sarcophagus.

This follows the Classic Maya ancestor cult: the dead were kept close, honoured
in rites when their tombs were reopened (*och k'ahk'*, "fire-entering"), and
consulted. The Council already works this way. Each seat speaks from its own
store of knowledge, and the living decide.

### F2. Guardrails

1. **The theme is display only.** It changes how the window looks and what its
   labels say. The prompts the engine sends stay the same. If prompts were
   themed, models would answer differently under each theme. Their prompt
   fingerprints would change, and blind comparisons across themes would no
   longer be fair. An optional `prompt_flavor` exists (F7) but is **off** by
   default. Sessions run with it on get their own leaderboard group.
2. **Blind aliases stay neutral in prompts.** The UI may show "Ancestor 2", but
   the models still see "Seat 2". Assign day-sign tiles by blind position,
   never by seat identity, so they cannot leak who a seat is.
3. **Respect the tradition.** The Popol Vuh is a K'iche' sacred text, and Maya
   peoples are alive today. Use names as given in a scholarly translation (for
   example Christenson, 2003) and cite the source in the code. Do not use gore
   or sacrifice imagery. Death in this theme means passage and rebirth, as in
   the Maize God story, not violence.
4. **Invented glyphs must be labelled as invented**, as AGENTS.md requires. Do
   not present a drawing as an attested glyph unless it is copied from a cited
   source under a licence that allows it.
5. **Respect reduced motion.** When `gtk-enable-animations` is false, every
   animation in this theme must become an instant state change.

### F3. Rounds as the houses of Xibalba

In the Popol Vuh, the Hero Twins survive a series of trial houses: the Dark
House, Razor House, Cold House, Jaguar House, Fire House and Bat House. Check
the K'iche' names against the chosen translation before they go into the UI.
Until then, show English names only.

| Council stage | Cooperation | Team competition | Death match | Why |
|---|---|---|---|---|
| R1 (independent) | **Dark House** | **Dark House** | **Dark House** | The Twins must keep their own light burning without seeing anyone else, just as each seat works blind. |
| R2 (peer critique) | **Razor House** | **Jaguar House** | **Bat House** | Blades cut each other in review. The jaguars are the opposing team. In a two-seat duel, the Bat House is the most deadly trial. |
| R3 (synthesis / final) | **Fire House** | **Fire House** | — | What survives the fire is refined. |
| Waiting for a manual paste | **Cold House** | (same) | (same) | Waiting in the cold. |
| Aj Pop + verdict | **The Ballcourt** | (same) | (same) | Judgment through the ballgame. |
| Reveal | **The Vision Serpent** | (same) | (same) | The ancestors' faces appear. |

How round states map to what is shown:

| State | Shown as |
|---|---|
| `running` | "Within the Dark House", with a slow ember pulse |
| `done` | "Came out of the Dark House" |
| `error` | "Fell in the Razor House", with the error text below |
| `skipped` | "Stays in the house" |
| retry | "Call again" |

### F4. Vocabulary (copy deck)

All UI strings live in one table, so swapping themes is a data change, not a
code change.

| Key | Living (current) | Dead (Xibalba) |
|---|---|---|
| `window_title` | Popol Nah | Popol Nah · Council of the Dead |
| `brief_label` | Shared brief | The question put to the dead |
| `start` | Start session | Call the ancestors |
| `seat_noun` | Seat | Ancestor |
| `advance` | Advance to Round N | Pass on to the House of N |
| `proceed_verdict` | Proceed to Verdict | Enter the Ballcourt |
| `skip_seat` | Skip seat for this round | Let them rest this round |
| `cast_reveal` | Cast verdict & reveal | Choose their counsel · call the serpent |
| `abort_save` | Abort & Save | Seal the tomb |
| `reopen_archive` | Open session | Fire-entering (reopen the tomb) |
| `archive_page` | Archive | The tombs |
| `leaderboard_page` | Leaderboard | The ancestral orchard |
| `low_sample` | low sample | sapling |
| `winner` | Winner | Their counsel prevails |
| `judge` | Aj Pop | Aj Pop (the living head of the house) |

The Markdown session file gets a matching line, `- **Sealed:** …`, alongside
the existing Convened/Closed calendar header.

### F5. Visual language

**Palette.** Reuse `themes/palette.toml`. Add one new colour:

| Role | Token | Hex |
|---|---|---|
| Background, the underworld | `obsidian` | `#111619` |
| Cards, the house walls | `slate` | `#243238` |
| Life, rebirth, the winner | `jade` | `#4FAE91` |
| Death, the tomb, errors | `cinnabar` | `#9E3B2E` (**new, proposed**) |
| Reveal, the serpent's light | `gold` | `#D7AF59` |
| Ember, running state | `copper` | `#C48B59` |
| Text | `limestone` | `#E5DDC9` |

Cinnabar is the red pigment found on royal bones, so it stands for the tomb
here. Before using it, test its contrast with limestone text. It must reach at
least 4.5:1, or limestone may only be used on it as large text.

**Visual elements:**

- **Mat-weave border** (*pop*) along the header. It links back to the name
  Popol Nah, the "mat house".
- **Descending timeline:** the round band from Step 15 becomes stairs going
  down. Each house tile lights up as it is passed, and the Ballcourt sits at
  the bottom.
- **Crossroads format picker:** in the Popol Vuh, a crossroads of four coloured
  roads (red, black, white, yellow) leads into Xibalba. The three formats plus
  Preview become the four roads. This is optional; keep the plain combo box as
  a fallback.
- **Ancestor tiles:** each blind position gets a day-sign tile, numbered
  starting from the session's Tzolk'in day. This uses the calendar code already
  added. The tile must not encode which seat it is.
- **Vision-serpent reveal:** each card rises out of an open serpent's mouth,
  using a revealer slide-up and fade, about 250 ms apart. The winning card gets
  a **jade bead** marker, taken from the jade placed in the mouths of the dead.
- **Ancestral orchard leaderboard:** each seat is a tree. Its height is the win
  rate, and fruit marks wins. Low-sample rows are greyed saplings. Underneath,
  the trees stay an accessible bar chart, with the same numbers available as
  text.

### F6. Motion and sound

| Moment | Motion | Duration |
|---|---|---|
| Round running | Ember pulse on the house tile | 2 s loop |
| House passed | Tile fills from the bottom | 300 ms |
| Reveal | Serpent mouth opens, then cards rise in sequence | 250 ms apart |

Sound is off by default. One optional cue at the reveal: a low drum or conch
sample. It must be a licensed or self-recorded file, and it must not be stored
in Git without a licence.

### F7. Architecture

- **Config:** `[general] theme = "living" | "dead"` and
  `prompt_flavor = false`. Both are optional and default to the living theme.
- **New module `components/ribbon/council_theme.py`:**
  - `STRINGS[theme][key]`
  - `HOUSES[format][round_index]`
  - `day_sign_for(alias_index, session_date)`
- `council.py` looks up every user-visible string here. No other logic changes.
- **CSS:** the window gets a `theme-dead` style class. All rules live under
  `#council.theme-dead` in `ribbon.css`, so the living theme is untouched.
- **Archive:** add `"theme"` to the JSON for reference. Leave it out of
  leaderboard grouping unless `prompt_flavor` was on.
- **Engine:** no changes, apart from the optional flavor line. When
  `prompt_flavor` is on, it is one neutral sentence ("You are an ancestor
  counselling the living.") placed after the skills block. It is recorded in
  the archive.

### F8. Steps (use the Part E shared preamble)

#### Step T1 · Theme plumbing and copy deck

> **Done 17 December 2026**, with one change of scope: `prompt_flavor` was
> left out. A setting with no effect would mislead, so it waits until the
> flavor line and its leaderboard grouping are built together. Implemented in
> `council_theme.py`, the `theme` key in `council_config.py`, and the editor's
> General tab. Tests confirm prompts are byte-identical across themes.

```text
Goal: add a theme switch with the living and dead copy decks.
Create council_theme.py with STRINGS for both themes (copy the exact strings
from Part F4 of docs/plans/council-master-sheet.md), HOUSES from F3, and
day_sign_for() built on components/tzolkin (load it as council_engine already
does). Add [general] theme and prompt_flavor to council_config (schema,
validation, serializer, editor General tab, council.md field table). Replace
the hard-coded UI strings in council.py with STRINGS lookups. The prompts the
engine builds must stay byte-identical when prompt_flavor is false: add a test
asserting that prompt_sha256 is unchanged between themes.
Commit: feat(council): add a theme switch and Xibalba copy deck
```

#### Step T2 · Xibalba stylesheet

> **Done 17 December 2026.** Obsidian is the ground (#0d1012 → #080a0b,
> with a smoky gradient and a faint top-edge highlight on cards and buttons,
> like volcanic glass). Jade and cinnabar are the only accents. Cinnabar
> #9E3B2E is used only for borders and fills: as text it is 2.8:1 on
> obsidian. Warning text uses #e8a597 (8.5:1). Every other text pair
> measured 6.8:1 or higher. The mat-weave header border is still to do.

```text
Goal: add #council.theme-dead styles in ribbon.css, using the F5 palette and
adding cinnabar. Check the contrast of every text/background pair (WCAG AA)
and report the ratios. Add the mat-weave header border as a CSS
repeating-linear-gradient or a small SVG drawn in the repo (label it
invented). Take an offscreen snapshot of each page in both themes.
Commit: feat(council): style the Council of the Dead theme
```

#### Step T3 · Houses timeline and ancestor tiles

```text
Goal: turn the Step 15 timeline into a descending stair of houses (names from
HOUSES), with house states as in F3, and give each blind alias a day-sign tile
from day_sign_for(). Add a test that the tile for alias N depends only on N
and the session date, never on seat_id. Animations must respect
gtk-enable-animations.
Commit: feat(council): add Xibalba house timeline and ancestor tiles
```

#### Step T4 · Vision-serpent reveal and jade bead

```text
Goal: in the dead theme, Step 16's reveal becomes the serpent sequence from F5.
Draw the serpent mouth with Cairo, or use an SVG drawn in the repo (label it
invented). Mark the winner's card with the jade bead. Without animations, the
whole sequence must reduce to a single static reveal.
Commit: feat(council): add the vision-serpent reveal
```

#### Step T5 · Ancestral orchard leaderboard

```text
Goal: in the dead theme, draw Step 17's win-rate bars as Cairo trees (height =
win rate, fruit = wins, low-sample rows as greyed saplings). Keep the
numbers and the table available to screen readers, as text.
Commit: feat(council): draw the leaderboard as an ancestral orchard
```

#### Step T6 · Folio and sound (optional)

```text
Goal: write "Sealed" in the session Markdown file when theme = dead; add the
optional reveal sound behind a setting, off by default, with its licence
recorded next to the file.
Commit: feat(council): seal Xibalba folios and add an optional reveal cue
```

**Order:** T1 can start now. T2 comes after Step 13 (the GUI smoke test), so
the theme's snapshots can be checked. T3–T5 build on Steps 15–17; they can
also be built straight into the dead theme and then backported to the living
one.

### F9. Sources to cite in code comments

- Allen J. Christenson, *Popol Vuh: The Sacred Book of the Maya* (2003): the
  houses of Xibalba, the crossroads, Hun Hunahpu.
- Patricia A. McAnany, *Living with the Ancestors* (1995; 2nd ed. 2013): the
  Preclassic ancestor cult.
- Merle Greene Robertson, *The Sculpture of Palenque*, vol. I (1983): the
  sarcophagus of K'inich Janaab Pakal (the ancestral orchard).
- Stephen Houston, David Stuart & Karl Taube, *The Memory of Bones* (2006):
  *och b'ih* ("entered the road") and the breath-flower death phrases.

---

## Appendix — Per-step prompt skeleton

Use this skeleton for any new step you add later:

```text
[Shared preamble]
Goal: <one sentence, user-visible outcome>
Gap IDs: <W#/G#>
Constraints: <files allowed, no-go areas, stdlib/GTK3 only>
Steps:
1. <inspect first: which files/commands to read>
2. <change>
3. <tests to add>
Acceptance: <observable checks, including a manual check for visible changes>
Report: commands run + results, screenshots for UI, rollback note if config touched
Commit: <type(scope): subject>
```
