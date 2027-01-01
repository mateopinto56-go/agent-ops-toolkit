English | [Español](README.es.md)

# agent-ops-toolkit

Four small command-line tools for people who run agents or other long jobs on their own machine. They stop a command that takes too long, check free memory before a heavy job starts, change the model of many agents at once, and name what is missing from a list of results.

They are not a sandbox: a command started with `bounded-run` keeps all your user's permissions.

## Try it with one command

```sh
uv run -q --script https://raw.githubusercontent.com/mateopinto56-go/agent-ops-toolkit/v0.3.0/bin/bounded-run --timeout 1 -- sleep 5
```

This stops `sleep 5` after one second and exits with 124. You need [uv](https://docs.astral.sh/uv/); there is nothing to clone.

![Terminal: bounded-run stops a five-second command after one second, exit 124. mem-gate says PRESSURE, free=22.9% swap=8114MB, and the heavy job does not start](docs/demo.gif)

The second command in the recording is `mem-gate && ./heavy-job`: the machine had 8114 MB in swap, over the default limit of 2048, so `heavy-job` did not start. Since v0.5.0 the line says it too: `PRESSURE: free=22.9% swap=8114MB (swap is over 2048MB)`.

> **If you use v0.1.0, you can lose a file:** its `bounded-run --log` empties the file it names, even when the command uses it, as in `bounded-run --log deploy.sh -- bash deploy.sh`. Since v0.2.0 it refuses to run if that file is the command, one of its arguments or its standard input. It cannot see a file named inside a longer text, as in `sh -c "cat data.txt"`, or one the command opens on its own: that file is still emptied. In any version, the safe choice is to give `--log` the name of a new file.

| Tool | What it does |
| --- | --- |
| `bin/bounded-run` | Run a command with a timeout (`--timeout`, 600 seconds by default; kills the process group, exit 124) and a capped console tail, shown when the command ends; the full output is kept in a log file. |
| `bin/mem-gate` | Exit 0 only if free memory and swap allow heavy work (macOS and Linux): by default, 15% free or more and 2048 MB of swap or less. Otherwise it says which limit was passed. Use as `mem-gate && start-job`. |
| `bin/profile-switch` | Apply a named profile (model and effort per agent) to a folder of agent JSON files, with `--dry` preview. If any target agent file is invalid JSON, nothing is written. |
| [`n-of-n`](tools/n-of-n/README.md) | Compare a list of items with a folder of results, and name the ones that are missing or empty. |

## Install

With [uv](https://docs.astral.sh/uv/), one command puts `bounded-run`, `mem-gate`, `profile-switch` and `n-of-n` on your PATH:

```sh
uv tool install git+https://github.com/mateopinto56-go/agent-ops-toolkit
```

If uv warns that its folder is not on your PATH, run `uv tool update-shell` and open a new terminal. `uv tool uninstall agent-ops-toolkit` removes the tools. Or from a clone:

```sh
git clone https://github.com/mateopinto56-go/agent-ops-toolkit.git && cd agent-ops-toolkit && chmod +x bin/*
export PATH="$PWD/bin:$PWD/tools/n-of-n/bin:$PATH"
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
```

`npm test` and `./launch-workers.sh` stand for your own command and script. `bounded-run` shows nothing until the command ends. To follow it, run `bounded-run --log test.log -- npm test` and, in another terminal, `tail -f test.log`.

`--log test` would work once and be refused the next time, because `test` is then a file and also an argument of `npm test`: use a name like `test.log`.

To try `profile-switch`, make an agent and a profile:

```sh
mkdir try-agents
echo '{"model": "big", "prompt": "Review the code"}' > try-agents/reviewer.json
echo '{"profiles": {"economy": {"reviewer": {"model": "small", "effort": "low"}}}}' > try-profiles.json
profile-switch apply economy --profiles try-profiles.json --agents-dir try-agents --dry
```

It says `would change: reviewer`; without `--dry`, it changes the file. [`examples/profiles.example.json`](examples/profiles.example.json) has two profiles with two agents each.

`profile-switch` expects one JSON file per agent, `<agents-dir>/<agent>.json` (for example `agents/reviewer.json`), and changes only its `model` and `effort`; an agent name can have spaces or accents, but one with a slash or a dot at the start is skipped; agents without a `.json` file are skipped, and a missing folder is an error.

## Tests

```sh
bash tests/run.sh
```

## License

MIT, see [LICENSE](LICENSE).
