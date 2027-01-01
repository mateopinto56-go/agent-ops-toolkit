English | [Español](README.es.md)

# n-of-n

You had 304 files to process. How many really have a result? `n-of-n` compares a list of items with a folder of outputs, names the ones that are missing or empty, and exits with 1 until it is 304 of 304.

One file, Python 3 standard library, no dependencies.

## See it

![Terminal: two of three files have a result and n-of-n names the missing one, exit 1; the result is added and it says 3 of 3, exit 0](docs/demo.gif)

## Usage

```sh
git clone https://github.com/mateopinto56-go/agent-ops-toolkit.git && cd agent-ops-toolkit/tools
n-of-n/bin/n-of-n list.txt results/
```

If you [installed the toolkit with uv](../../README.md#install), there is nothing to clone: the command is `n-of-n list.txt results/`.

`list.txt` has one item per line: a file name, a path or any name. A `.json` file with a list of strings also works.

An item is done when the folder, or a folder inside it, has a file with the same name and content in it. The extension does not matter: `videos/one.mp4` is done when there is a `results/one.json`.

| Option | What it does |
|---|---|
| `--ext .json` | counts only outputs with that extension |
| `--suffix=-summary` | outputs are named `one-summary.json` instead of `one.json` |

Exit codes: `0` everything is there, `1` something is missing or empty, `2` the check could not be done (no list, an empty list, no folder).

## Limits

- It checks that the file exists and is not empty. It does not check that the result is right or finished.
- It compares names, not folders. Two items such as `a/one.mp4` and `b/one.mp4` would share one output name, so it stops with `2` instead of counting one result twice.
- The extension is what comes after the last dot: an item called `v1.2` is looked for as `v1`.
- Any file with that name counts, also the original or a `one.log`. Use `--ext` to ask for one type.
- Files in the folder that are not in the list are ignored.

## Tests

```sh
bash n-of-n/tests/run.sh
```

MIT, see [LICENSE](../../LICENSE).
