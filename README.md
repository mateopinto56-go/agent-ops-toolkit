English | [Español](README.es.md)

# agent-ops-toolkit

Three small command-line tools for people who run agents or other long jobs on their own machine. They stop a command that takes too long, check free memory before a heavy job starts, and change the model of many agents at once.

They are not a sandbox: a command started with `bounded-run` keeps all your user's permissions.

> **Known problem (22 December 2026):** `bounded-run --log` can erase your own file. If `--log` names a file that the command uses, for example `bounded-run --log deploy.sh -- bash deploy.sh`, that file is emptied before the command starts and its content is lost. It happens in every version since v0.1.0. Until this notice is gone, give `--log` the name of a new file, or leave it out: the log then goes to a temporary file.

| Tool | What it does |
| --- | --- |
| `bin/bounded-run` | Run a command with a timeout (`--timeout`, 600 seconds by default; kills the process group, exit 124) and a capped console tail; the full output is kept in a log file. |
| `bin/mem-gate` | Exit 0 only if free memory and swap allow heavy work (macOS and Linux). Use as `mem-gate && start-job`. |
| `bin/profile-switch` | Apply a named profile (model and effort per agent) to a folder of agent JSON files, with `--dry` preview. If any target agent file is invalid JSON, nothing is written. |

## Install

```sh
git clone https://github.com/mateopinto56-go/agent-ops-toolkit.git && cd agent-ops-toolkit && chmod +x bin/*
export PATH="$PWD/bin:$PATH"
```

Python 3.8+. Standard library only.

## We install it for you

Rather not set it up yourself? We can do it for you:

- put `bounded-run` and `mem-gate` in front of your agents, CI jobs or scheduled tasks;
- tune timeouts, log tails, memory thresholds and `profile-switch` profiles to your machines;
- leave it tested, documented and handed over to your team.

Tell us what you run today and you get scope and timeline before any work starts: [We install it for you](https://github.com/mateopinto56-go/agent-ops-toolkit/blob/main/docs/lo-instalamos.md?utm_source=github&utm_medium=readme&utm_campaign=agent-ops-toolkit).

## Example

To try it without any file of your own:

```sh
bounded-run --timeout 2 -- sleep 10
```

It stops the command after 2 seconds and prints `exit=124` with the path of the log. With your own commands:

```sh
bounded-run --timeout 120 --tail 2000 -- npm test
mem-gate --min-free-pct 20 --max-swap-mb 1024 && ./launch-workers.sh
profile-switch apply economy --profiles examples/profiles.example.json --agents-dir ./agents --dry
```

`npm test`, `./launch-workers.sh` and `./agents` stand for your own command, script and agents folder (none is in this repository). `profile-switch` expects one JSON file per agent, `<agents-dir>/<agent>.json` (for example `agents/reviewer.json`), and changes only its `model` and `effort`; agents without a `.json` file are skipped, and a missing folder is an error.

## Tests

```sh
bash tests/run.sh
```

## License

MIT, see [LICENSE](LICENSE).
