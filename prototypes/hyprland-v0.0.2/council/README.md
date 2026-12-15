# ChaacUX council

Ask one question to several AI agents at once. They can **pitch** against
each other, work in **teams**, or answer **all** together. A judge model
picks the winner or merges the answers.

| Mode | What happens |
| --- | --- |
| `pitch` | Every agent answers alone. The judge explains and names the strongest answer. |
| `team` | Agents split by `team`. Inside a team, each member improves the previous draft. The judge picks the winning team. |
| `all` | Every agent answers alone. The judge writes one combined answer. |

## Agents and providers

`council.toml` sets up five agents, one per service:

| Agent | Provider | How it is called |
| --- | --- | --- |
| Chaac | Claude | Official `anthropic` SDK, `claude-opus-5-5` |
| Itzamna | ChatGPT | OpenAI API (`OPENAI_API_KEY`). **Off until you set its model id.** |
| Kawiil | Gemini | Gemini's OpenAI-compatible endpoint (`GEMINI_API_KEY`) |
| Ixchel | OpenCode | `opencode run "<prompt>"` with your OpenCode settings |
| Kinich | Factory | `droid exec "<prompt>"`, read-only by default (`FACTORY_API_KEY`) |

The judge is Claude. CLI agents run in an empty temporary folder so they
cannot read or change your files. An agent whose key or tool is missing is
dropped from that round, and the rest carry on.

Keys come from the environment and never go in the config file. For Claude:

```sh
pip install anthropic
ant auth login   # or set ANTHROPIC_API_KEY
```

Claude calls opt in to server-side refusal fallbacks (`fallbacks="default"`),
so a declined request is retried on a suitable model in the same call.

## Use it

```sh
python3 council.py --mode pitch "Name three ways to cut boot time on Void"
python3 council.py --mode all --jsonl "..."   # JSON events, one per line
python3 widget.py                             # the panel (Alt+A in the prototype)
```

The widget is a GTK 3 layer-shell panel on the right edge. Type a prompt,
pick a mode, and press **Convene**. Escape hides it.

## Tests

```sh
python3 -B -m unittest discover -s council -v
```

16 tests cover the three modes with fake models, dropped agents, config
loading, and the CLI and OpenAI backends. No real API is called. The widget
has not been run yet, since this sandbox has no GTK.
