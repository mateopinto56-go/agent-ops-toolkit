# Changelog

What changed in each release, newest first. Versions follow [Semantic Versioning](https://semver.org).

## [v0.5.0](https://github.com/mateopinto56-go/agent-ops-toolkit/releases/tag/v0.5.0) - 2027-01-01

- New: when `mem-gate` ends with 1 because of a limit, its line says which one: `PRESSURE: free=22.9% swap=8114MB (swap is over 2048MB)`. The start of the line and the exit codes do not change.
- `n-of-n` said that a result was missing when its name had an accent stored in another way: `ñ` can be one character or two, and a list typed by hand and a file that comes from another computer may not agree. Now both count as the same name, also in `--suffix`.
- When nobody reads the rest of the output (`| head -1`), `bounded-run`, `n-of-n` and `profile-switch` could print a traceback and change the exit code. Now `bounded-run` gives the code of the command, and the other two give the one they would give without the pipe.
- For the same reason, `profile-switch apply` could stop with only some of the files changed, for example with `PYTHONUNBUFFERED=1`. Now it goes on to the end. If the disk of the output is full, it also finishes, says so and ends with 1.
- `n-of-n` printed a traceback, and not the list, if the console could not show a character of a name. Now it writes that character as a code, such as `\u6f22`.
- The help of `n-of-n` gave `-summary` as an example for `--suffix`, but `--suffix -summary` is an error. It now says `--suffix=-summary`.
- README: an example of `profile-switch` that you can paste, how to follow the output of `bounded-run` while the command works, and `n-of-n` in the table with the other three tools.

## [v0.4.0](https://github.com/mateopinto56-go/agent-ops-toolkit/releases/tag/v0.4.0) - 2026-12-31

- New: `uv tool install git+https://github.com/mateopinto56-go/agent-ops-toolkit` installs the four tools and puts them on your PATH. The tools themselves do not change.
- From a clone, the line of the README puts `n-of-n` on your PATH too. It left it out.

## [v0.3.0](https://github.com/mateopinto56-go/agent-ops-toolkit/releases/tag/v0.3.0) - 2026-12-30

- New: [`n-of-n`](tools/n-of-n/README.md) compares a list of items with a folder of results, and names the ones that are missing or empty.

## [v0.2.0](https://github.com/mateopinto56-go/agent-ops-toolkit/releases/tag/v0.2.0) - 2026-12-23

Fixes `bounded-run --log`, which in v0.1.0 could empty the script or the data file that the command was about to use, and a false `OK` from `mem-gate` on some Macs. **Some exit codes change, and a profile may now set only `model` and `effort`, as text.**

### What was wrong

- `bounded-run --log deploy.sh -- bash deploy.sh` emptied `deploy.sh` before starting it, and its content was lost.
- If `bounded-run` got SIGTERM, SIGINT or SIGHUP, for example with Ctrl-C, the command it had started went on without it.
- `bounded-run --timeout nan` did not stop the command at any time.
- On a Mac with a language that uses a decimal comma, `mem-gate` read swap as 0 and could say `OK` with more swap in use than the limit.
- On a Mac, with the short `PATH` of cron, `mem-gate` did not find `sysctl` and always ended with 1, so in `mem-gate && job` the job never started.
- `mem-gate` ignored `MEM_GATE_SWAP_MB` if it was set on its own.
- `profile-switch apply` wrote each file as it went. One invalid agent file left the profile half applied.
- A profile could overwrite any key of an agent file, such as its prompt, and not only `model` and `effort`.
- `profile-switch apply` skipped agents with spaces, accents or a leading underscore in their name, and still ended with 0.
- If the agents folder did not exist, `profile-switch` ended with 0 as if all was well.

### What changes in `bounded-run`

- If the file of `--log` already exists and is the same file as the command, one of its arguments (the whole argument, or what follows its first `=`) or its standard input, it exits with 2 before opening the log or starting anything. Files are compared, not names, so `./`, an absolute path or a link make no difference.
- That also refuses a command that writes to its own log by name, such as `bounded-run --log out.log -- tool --output=out.log`, once `out.log` exists. And `bounded-run --log test -- npm test` works the first time and stops the second, because `test` is then a file and also an argument.
- When it is stopped by SIGTERM, SIGINT or SIGHUP, it kills the process group of the command and exits with 128 plus the signal number. Started with `nohup`, it still survives when the terminal closes.
- A command ended by a signal gives 128 plus the signal number: 143 for SIGTERM, where it was 241. One that cannot start gives 127, where it was a traceback and 1.
- If the system does not let it kill the process group on timeout (the command itself runs as another user, as with `sudo program`), it says so and ends with 124 instead of a traceback. If only part of the group belongs to another user, that part survives without a warning, as before.
- A `--timeout` that is `nan` or negative, a negative `--tail` or a log file that cannot be opened is a usage error, with exit code 2, and nothing runs.
- `--tail 0` prints no output. It used to print all of it.
- Only the end of the log is loaded in memory.
- A console that cannot show a character, such as one in ISO 8859-1, or a standard output closed from the start (`>&-`), no longer hides the exit code of the command. A pipe closed halfway (`| head -1`), or the `C` language with Python's UTF-8 mode switched off by hand, behaves as before.
- `--help` and the README say that it stops a command after 600 seconds if you do not pass `--timeout`. It always did.

### What changes in `mem-gate`

- On a Mac where swap cannot be read, it stops with an error and exit code 1 instead of counting 0. Set `MEM_GATE_SWAP_MB` to go on.
- A `MEM_GATE_*` value that is not a number gives a clear error instead of a traceback.

### What changes in `profile-switch`

- `apply` reads every file first. If one is invalid or cannot be read, it writes nothing and exits with 1.
- If a write fails, for example on a full disk, it puts the old content of that file back, says which file it is and exits with 1. If it cannot put it back, it says that the file is damaged. Files of the same profile written before it stay changed.
- A profile that sets anything other than `model` and `effort`, or gives them a value that is not text, such as `null` or a number, is an error. So is a profile or an agent that is not an object, such as a comment written as `"_comment": "text"`: v0.1.0 passed over it. One such entry makes the whole profiles file invalid, so `status` and the other profiles stop too.
- `apply` changes the agents it used to skip for their name, if their file exists. Paths and names that start with a dot are still skipped.
- `status` reports an invalid agent file, goes on with the others and exits with 1. It used to stop there with a traceback. It no longer lists files that start with a dot.
- A folder of agents that does not exist is an error.
- In the agent files it changes, accented letters are written as they are, not as `\u` escapes.
- A profiles file that starts with a byte order mark is read, and one that is missing or malformed gives a clear error.
- Profiles and agent files are always read and written as UTF-8. v0.1.0 used the encoding of the system, which could garble accented letters. Save as UTF-8 any file that uses another encoding.
- `apply` without a profile name is a usage error, with exit code 2 instead of 1. An unknown name still gives 1, and now lists the profiles there are.

### What you need to do

- If a script reads the exit code of `bounded-run`, check it against the codes above.
- If a script uses the same `--log` name each time, make sure that name is not also a word of the command. A name like `test.log` works.
- If a command needs more than 600 seconds, pass a longer `--timeout`, or `inf` for no limit.
- If your profiles set other keys, move them to the agent files. If they use `null` or a number for `model` or `effort`, write text or take the key out. Take comments out of the `profiles` object.
- Run `profile-switch apply` with `--dry` once before you apply a profile: it can now change agents that were skipped before.
- If you applied a profile with a copy of `main` taken between 13 and 22 December 2026 (from commit `a34647d` until `e471432`, which fixes it), check that no agent file is empty, and restore an empty one from a copy. That code could empty a file with half of an emoji written as an escape, such as `\ud83d`. v0.1.0 does not have this problem.

### Known limits

`bounded-run --log` still empties these files if you name them:

- One named inside a longer text: `sh -c "cat data.txt"`, `-odata.txt`, `@data.txt`.
- One that the command opens on its own, or finds in another folder: a `Makefile`, `make -C sub data.txt`, or a program that another one looks up in `PATH`, as in `env tool`.
- One that receives the output of `bounded-run` itself: `bounded-run --log all.log -- echo a >> all.log`.

The safe choice is to give `--log` the name of a new file.

Thanks to @sutharson-k for the `--tail` fixes (#10) and for the clearer errors when the profile name is missing or unknown (#11), and to @gianluca100g-cpu for the 127 exit code of a command that cannot start (#12).

## [v0.1.0](https://github.com/mateopinto56-go/agent-ops-toolkit/releases/tag/v0.1.0) - 2026-12-11

### What's Changed
- Enable Dependabot for GitHub Actions ([#1](https://github.com/mateopinto56-go/agent-ops-toolkit/pull/1))
- Add CONTRIBUTING guide ([#4](https://github.com/mateopinto56-go/agent-ops-toolkit/pull/4))
- chore(deps): bump actions/checkout from 4 to 7 by dependabot[bot] ([#3](https://github.com/mateopinto56-go/agent-ops-toolkit/pull/3))
- chore(deps): bump actions/setup-python from 5 to 7 by dependabot[bot] ([#2](https://github.com/mateopinto56-go/agent-ops-toolkit/pull/2))
- docs: add FUNDING.yml and an install-for-you link ([#227](https://github.com/mateopinto56-go/agent-ops-toolkit/pull/227))
