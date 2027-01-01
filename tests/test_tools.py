import contextlib, errno, importlib.machinery, importlib.util, io, json, os, signal, struct, subprocess, sys, tempfile, time, unittest
from unittest import mock
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent / "bin"

def run(tool, *a, env=None):
    return subprocess.run([sys.executable, str(BIN / tool), *map(str, a)], capture_output=True, text=True, env={**os.environ, **(env or {})})

def nobody_reads(tool, *a):
    """Run it with a standard output that nobody reads any more, as after | head -1."""
    r, w = os.pipe(); os.close(r)
    try:
        return subprocess.run([sys.executable, str(BIN / tool), *map(str, a)], stdout=w, stderr=subprocess.PIPE, text=True)
    finally:
        os.close(w)

def load(tool):
    loader = importlib.machinery.SourceFileLoader(tool.replace("-", "_"), str(BIN / tool))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader)); loader.exec_module(m)
    return m

class BoundedRun(unittest.TestCase):
    def test_exit_code_and_log(self):
        log = Path(tempfile.mkdtemp()) / "o.log"
        r = run("bounded-run", "--log", log, "--", "sh", "-c", "echo hi; exit 3")
        self.assertEqual(r.returncode, 3); self.assertIn("exit=3", r.stdout); self.assertEqual(log.read_text(), "hi\n")

    def test_tail_truncates_but_log_is_full(self):
        log = Path(tempfile.mkdtemp()) / "o.log"
        r = run("bounded-run", "--tail", "10", "--log", log, "--", "sh", "-c", "seq 1 1000")
        self.assertIn("omitted, see log ...]\n\n999\n1000\n\nexit=0", r.stdout); self.assertGreater(len(log.read_text()), 1000)

    def test_a_huge_output_is_not_loaded_in_memory(self):
        code = ("import resource, subprocess, sys; r = subprocess.run(sys.argv[1:], stdout=subprocess.PIPE).stdout\n"
                "print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // (1024 if sys.platform == 'darwin' else 1), len(r))")
        r = subprocess.run([sys.executable, "-c", code, sys.executable, str(BIN / "bounded-run"), "--tail", "10", "--",
                            sys.executable, "-c", "import os; os.ftruncate(1, 200 << 20)"], capture_output=True, text=True)
        peak_kb, printed = map(int, r.stdout.split())
        self.assertLess(peak_kb, 100 << 10); self.assertLess(printed, 1000)

    def test_tail_larger_than_any_memory_prints_everything(self):
        r = run("bounded-run", "--tail", 10 ** 30, "--", "echo", "hello")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue(r.stdout.startswith("hello\n"))

    def test_tail_zero_prints_no_output(self):
        r = run("bounded-run", "--tail", "0", "--", "sh", "-c", "echo hello")
        self.assertNotIn("hello", r.stdout); self.assertIn("exit=0", r.stdout)

    def test_output_under_tail_is_printed_in_full(self):
        r = run("bounded-run", "--tail", "10", "--", "sh", "-c", "echo hello")
        self.assertIn("hello", r.stdout); self.assertNotIn("omitted", r.stdout)

    def test_negative_tail_is_rejected(self):
        r = run("bounded-run", "--tail", "-1", "--", "sh", "-c", "echo hello")
        self.assertEqual(r.returncode, 2)

    def test_timeout_returns_124(self):
        r = run("bounded-run", "--timeout", "0.5", "--", "sleep", "30")
        self.assertEqual(r.returncode, 124)

    def test_a_limit_of_zero_seconds_is_accepted(self):
        self.assertEqual(run("bounded-run", "--timeout", "0", "--", "sleep", "30").returncode, 124)

    def test_bad_timeout_is_a_usage_error_and_nothing_runs(self):
        marker = Path(tempfile.mkdtemp()) / "ran"
        for bad in ("nan", "-1"):
            with self.subTest(bad):
                r = run("bounded-run", f"--timeout={bad}", "--", "sh", "-c", "touch \"$1\"; exec sleep 1.3147", "sh", marker)
                self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("--timeout", r.stderr)
                self.assertNotIn("Traceback", r.stderr); self.assertFalse(marker.exists())

    def test_infinite_or_huge_timeout_means_no_limit_in_practice(self):
        for value in ("inf", "1e300", "1e9"):
            with self.subTest(value):
                r = run("bounded-run", "--timeout", value, "--", "sh", "-c", "sleep 0.2; exit 3")
                self.assertEqual(r.returncode, 3, r.stderr)

    def test_default_limits_are_the_ones_in_the_help(self):
        out = run("bounded-run", "--help").stdout
        self.assertIn("--timeout 600", out); self.assertIn("--tail 4000", out)
        self.assertIn("[... 1 bytes omitted", run("bounded-run", "--", "head", "-c", "4001", "/dev/zero").stdout)
        m = load("bounded-run"); clock = iter([0, 599.9, 600, 10 ** 6])
        with mock.patch.object(m.time, "monotonic", side_effect=clock), mock.patch.object(m.signal, "signal"), \
             mock.patch.object(sys, "argv", ["bounded-run", "--", "sleep", "30"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(m.main(), 124)
        self.assertEqual(next(clock, None), 10 ** 6)  # stopped at 600, not later

    def test_a_console_without_the_character_keeps_the_exit_code(self):
        r = run("bounded-run", "--", "sh", "-c", r"printf '\342\234\223 fine'; exit 3", env={"PYTHONIOENCODING": "latin-1"})
        self.assertEqual(r.returncode, 3, r.stderr); self.assertIn("? fine\nexit=3", r.stdout)

    def test_closed_standard_output_keeps_the_exit_code(self):
        for code in (0, 3):
            r = subprocess.run(["sh", "-c", '"$@" >&-', "sh", sys.executable, str(BIN / "bounded-run"), "--tail", "2", "--", "sh", "-c", f"echo hello; exit {code}"],
                               capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stderr), (code, ""))

    def test_a_reader_that_has_gone_keeps_the_exit_code(self):
        for code in (0, 3):
            r = nobody_reads("bounded-run", "--tail", "900000", "--", "sh", "-c", f"head -c 900000 /dev/zero; exit {code}")
            self.assertEqual((r.returncode, r.stderr), (code, ""))

    def test_a_command_that_cannot_start_returns_127_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "o.log"; plain = Path(tmp) / "not-executable"; plain.write_text("#!/bin/sh\nexit 0\n"); plain.chmod(0o644)
            script = Path(tmp) / "no-shebang"; script.write_text("echo hi\n"); script.chmod(0o755)
            for command in (Path(tmp) / "missing", plain, script, script / "below-a-file"):
                with self.subTest(command.name):
                    r = run("bounded-run", "--log", log, "--", command)
                    self.assertEqual((r.returncode, r.stdout.strip(), log.read_bytes()), (127, f"exit=127 log={log}", b""))
                    self.assertEqual(len(r.stderr.splitlines()), 1, r.stderr); self.assertIn(str(command), r.stderr)

    def test_signal_death_reports_128_plus_signal(self):
        r = run("bounded-run", "--", "sh", "-c", "kill -TERM $$")
        self.assertEqual(r.returncode, 143); self.assertIn("exit=143", r.stdout)

    def test_sigterm_kills_child_group_and_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            pidfile = Path(tmp) / "pid"
            p = subprocess.Popen([sys.executable, str(BIN / "bounded-run"), "--", "sh", "-c", f"echo $$ > {pidfile}; exec sleep 30"], stdout=subprocess.PIPE, text=True)
            for _ in range(100):
                if pidfile.exists() and pidfile.read_text().strip(): break
                time.sleep(0.05)
            child = int(pidfile.read_text())
            p.send_signal(signal.SIGTERM)
            out, _ = p.communicate(timeout=10)
            self.assertEqual(p.returncode, 143); self.assertIn("exit=143", out)
            time.sleep(0.2)
            with self.assertRaises(ProcessLookupError):
                os.kill(child, 0)

    def test_a_signal_that_comes_while_popen_holds_its_lock_does_not_hang(self):
        p = subprocess.run([sys.executable, str(BIN.parent / "tests" / "signal_at_lock.py"), str(BIN / "bounded-run"), "--", "sleep", "30"], stdout=subprocess.PIPE, text=True, timeout=20)
        self.assertEqual(p.returncode, 143); self.assertIn("exit=143", p.stdout)

    def test_a_signal_still_ends_it_when_nobody_reads_its_output(self):
        with tempfile.TemporaryDirectory() as tmp:  # the command is over and the last print waits for a full pipe
            done = Path(tmp) / "done"
            p = subprocess.Popen([sys.executable, str(BIN / "bounded-run"), "--tail", "1000000", "--log", str(Path(tmp) / "log"), "--", "sh", "-c", f"head -c 900000 /dev/zero; touch {done}"], stdout=subprocess.PIPE)
            while not done.exists():
                self.assertIsNone(p.poll()); time.sleep(0.05)
            time.sleep(1); p.send_signal(signal.SIGTERM)
            try: self.assertEqual(p.wait(10), -signal.SIGTERM)
            finally: p.kill(); p.stdout.close(); p.wait()

    def test_nohup_keeps_the_command_when_the_terminal_closes(self):
        for prefix, code in ((["nohup"], 7), ([], 129)):
            with self.subTest(prefix), tempfile.TemporaryDirectory() as tmp:
                ready = Path(tmp) / "ready"
                p = subprocess.Popen([*prefix, sys.executable, str(BIN / "bounded-run"), "--", "sh", "-c", f"touch {ready}; sleep 3; exit 7"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                while not ready.exists():
                    self.assertIsNone(p.poll()); time.sleep(0.05)
                time.sleep(0.5)
                p.send_signal(signal.SIGHUP)
                out, _ = p.communicate(timeout=60)
                self.assertEqual(p.returncode, code); self.assertIn(f"exit={code}", out)

    def test_timeout_kills_processes_started_by_the_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            pidfile = Path(tmp) / "pid"
            r = run("bounded-run", "--timeout", "2", "--", "sh", "-c", f"sleep 30 & echo $! > {pidfile}; wait")
            self.assertEqual(r.returncode, 124)
            grandchild = int(pidfile.read_text())
            with self.assertRaises(ProcessLookupError):
                for _ in range(100):
                    os.kill(grandchild, 0); time.sleep(0.05)

    def test_timeout_of_a_command_that_may_not_be_killed_is_reported(self):
        # what the system answers when the command runs as another user, as with sudo
        m = load("bounded-run"); out, err = io.StringIO(), io.StringIO()
        for command, text in (("sleep 3", "still running"), ("sleep 0.6", "")):
            with self.subTest(command), mock.patch.object(m.os, "killpg", side_effect=PermissionError(errno.EPERM, "Operation not permitted")), \
                 mock.patch.object(sys, "argv", ["bounded-run", "--timeout", "0.3", "--", "sh", "-c", command]), mock.patch.object(m.signal, "signal"), \
                 contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(m.main(), 124); self.assertIn("exit=124", out.getvalue())
                self.assertIn(text, err.getvalue()); self.assertEqual(bool(text), "bounded-run:" in err.getvalue())  # Python may add its own ResourceWarning
            err.truncate(0); err.seek(0)

    def test_unwritable_log_fails_cleanly(self):
        r = run("bounded-run", "--log", "/nonexistent-dir/x.log", "--", "true")
        self.assertEqual(r.returncode, 2); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("cannot open log file", r.stderr)

    def test_a_log_that_the_command_uses_is_refused_and_kept(self):
        d = Path(tempfile.mkdtemp()); script = d / "task.sh"; data = d / "data.txt"; ran = d / "ran"
        text = f"#!/bin/sh\ntouch '{ran}'\n"; script.write_text(text); script.chmod(0o755); data.write_text("keep me\n")
        (d / "sym.txt").symlink_to(data); os.link(data, d / "hard.txt"); (d / "bin").mkdir(); os.link(data, d / "bin" / "plain")
        cases = [("task.sh", ["./task.sh"]), ("./task.sh", [script]), (script, ["sh", "task.sh"]), ("task.sh", ["task.sh"]),
                 ("data.txt", ["./task.sh", data]), ("sym.txt", ["./task.sh", "data.txt"]), ("data.txt", ["./task.sh", "x", "sym.txt"]),
                 ("hard.txt", ["./task.sh", "data.txt"]), ("data.txt", ["./task.sh", "--input=./data.txt"]), ("data.txt", ["./task.sh", "in=hard.txt"]),
                 ("data.txt", ["data.txt"]), ("bin/plain", ["plain"])]  # these two cannot start: not executable
        if (d / "DATA.TXT").exists():  # a disk that takes both cases for the same name, as on most Macs
            cases.append(("DATA.TXT", ["./task.sh", "data.txt"]))
        def check(log, command, path=f"{d}{os.pathsep}{d / 'bin'}{os.pathsep}{os.environ['PATH']}", **kw):
            r = subprocess.run([sys.executable, str(BIN / "bounded-run"), "--log", str(log), "--", *map(str, command)], cwd=d, capture_output=True, text=True,
                               env={**os.environ, "PATH": path}, **kw)
            self.assertEqual((script.read_text(), data.read_text()), (text, "keep me\n"), "a file of the user was emptied")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("same file", r.stderr); self.assertFalse(ran.exists())
        for log, command in cases:
            with self.subTest(log=str(log), command=list(map(str, command))):
                script.write_text(text); data.write_text("keep me\n")
                check(log, command)
        with self.subTest("a script named without ./ and outside PATH"):
            script.write_text(text); data.write_text("keep me\n")
            check("task.sh", ["task.sh"], path=os.environ["PATH"])
        with self.subTest("standard input"), open(data) as fh:
            script.write_text(text)
            check("data.txt", ["./task.sh"], stdin=fh)

    def test_a_log_that_exists_and_the_command_does_not_use_is_written_again(self):
        d = Path(tempfile.mkdtemp()); (d / "o.log").write_text("old\n" * 9); (d / "echo").write_text("not the command\n")
        for log, command in (("o.log", ["echo", "new"]), ("echo", ["echo", "new"]), ("/dev/null", ["cat", "/dev/null"])):
            with self.subTest(log):
                r = subprocess.run([sys.executable, str(BIN / "bounded-run"), "--log", log, "--", *command], cwd=d, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                if log != "/dev/null":
                    self.assertEqual((d / log).read_text(), "new\n")

class MemGate(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(run("mem-gate", env={"MEM_GATE_FREE_PCT": "40", "MEM_GATE_SWAP_MB": "10"}).returncode, 0)

    def test_low_free_blocks(self):
        self.assertEqual(run("mem-gate", env={"MEM_GATE_FREE_PCT": "5"}).returncode, 1)

    def test_min_free_pct_sets_the_threshold(self):
        for minimum, code in (("40", 0), ("41", 1)):
            r = run("mem-gate", "--min-free-pct", minimum, env={"MEM_GATE_FREE_PCT": "40", "MEM_GATE_SWAP_MB": "0"})
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)

    def test_swap_blocks(self):
        self.assertEqual(run("mem-gate", env={"MEM_GATE_FREE_PCT": "50", "MEM_GATE_SWAP_MB": "9000"}).returncode, 1)

    def test_default_limits_are_the_ones_in_the_help(self):
        """15% free and 2048 MB of swap: exactly there it is still OK, and one step further it is not."""
        for free, swap, code in (("15", "2048", 0), ("14.9", "2048", 1), ("15", "2048.5", 1)):
            with self.subTest(free=free, swap=swap):
                r = run("mem-gate", env={"MEM_GATE_FREE_PCT": free, "MEM_GATE_SWAP_MB": swap})
                self.assertEqual(r.returncode, code, r.stdout + r.stderr)

    def test_it_says_which_limit_was_passed(self):
        for free, swap, why in (("22.9", "8114", " (swap is over 2048MB)"), ("5", "0", " (free is under 15%)"),
                                ("5", "8114", " (free is under 15%, swap is over 2048MB)"), ("40", "0", "")):
            with self.subTest(free=free, swap=swap):
                r = run("mem-gate", env={"MEM_GATE_FREE_PCT": free, "MEM_GATE_SWAP_MB": swap})
                self.assertEqual(r.stdout, f"{'PRESSURE' if why else 'OK'}: free={float(free):.1f}% swap={swap}MB{why}\n")
        r = run("mem-gate", "--max-swap-mb", "1234567", env={"MEM_GATE_FREE_PCT": "50", "MEM_GATE_SWAP_MB": "2000000"})
        self.assertIn("(swap is over 1234567MB)", r.stdout)

    def test_swap_override_works_on_its_own(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("MEM_GATE_")}
        r = subprocess.run([sys.executable, str(BIN / "mem-gate"), "--min-free-pct", "0", "--max-swap-mb", "100"],
                           capture_output=True, text=True, env={**env, "MEM_GATE_SWAP_MB": "987654"})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("swap=987654MB", r.stdout)

    def test_invalid_override_fails_cleanly(self):
        for env in ({"MEM_GATE_FREE_PCT": "lots"}, {"MEM_GATE_FREE_PCT": "50", "MEM_GATE_SWAP_MB": "x"}):
            r = run("mem-gate", env=env)
            self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
            self.assertIn("must be a number", r.stderr)

    def mac(self, env, swap="total = 10240.00M  used = 9000.31M  free = 1239.69M  (encrypted)"):
        """Run mem-gate as on a Mac: sysctl lives in /usr/sbin and writes decimals the way the language does."""
        def fake(cmd, env=None, **_):
            env = os.environ if env is None else env
            if cmd[0] == "sysctl" and "/usr/sbin" not in env.get("PATH", "").split(":"):
                raise FileNotFoundError(errno.ENOENT, "No such file or directory", "sysctl")
            comma = env.get("LC_ALL", "").startswith("es_ES")
            out = {"vm_stat": "Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:   100.\nPages inactive:  300.\nPages speculative: 100.\n",
                   "hw.memsize": str(16384 * 1000), "vm.swapusage": swap.replace(".", ",") if comma else swap}[cmd[-1]]
            return subprocess.CompletedProcess(cmd, 0, out, "")
        m = load("mem-gate"); out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "platform", "darwin"), \
             mock.patch.object(sys, "argv", ["mem-gate"]), mock.patch.object(m.subprocess, "run", fake), contextlib.redirect_stdout(out):
            try:
                return m.main(), out.getvalue()
            except SystemExit as exc:
                return exc.code, out.getvalue()

    def test_mac_swap_is_read_whatever_the_decimal_mark_of_the_language(self):
        for lang in ("C", "es_ES.UTF-8"):
            with self.subTest(lang):
                self.assertEqual(self.mac({"PATH": "/usr/bin:/usr/sbin", "LC_ALL": lang}), (1, "PRESSURE: free=50.0% swap=9000MB (swap is over 2048MB)\n"))

    def test_mac_finds_sysctl_with_the_short_path_of_cron(self):
        self.assertEqual(self.mac({"PATH": "/usr/bin:/bin"}), (1, "PRESSURE: free=50.0% swap=9000MB (swap is over 2048MB)\n"))

    def test_mac_swap_that_cannot_be_read_is_not_taken_as_zero(self):
        code, out = self.mac({"PATH": "/usr/bin:/usr/sbin"}, swap="")
        self.assertIn("cannot read swap", str(code)); self.assertEqual(out, "")
        self.assertEqual(self.mac({"PATH": "/usr/bin:/usr/sbin", "MEM_GATE_SWAP_MB": "7"}, swap=""), (0, "OK: free=50.0% swap=7MB\n"))

class ProfileSwitch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); (self.d / "agents").mkdir()
        (self.d / "agents" / "builder.json").write_text(json.dumps({"model": "old", "effort": "low", "prompt": "keep me"}))
        self.prof = self.d / "p.json"
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": {"model": "new/x", "effort": "high"}, "ghost": {"model": "z"}}}}))

    def test_dry_changes_nothing(self):
        r = run("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents", "--dry")
        self.assertIn("would change: builder", r.stdout)
        self.assertEqual(json.loads((self.d / "agents" / "builder.json").read_text())["model"], "old")

    def test_apply_changes_only_model_and_effort(self):
        run("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        cur = json.loads((self.d / "agents" / "builder.json").read_text())
        self.assertEqual((cur["model"], cur["effort"], cur["prompt"]), ("new/x", "high", "keep me"))
        self.assertIn("matches=stable", run("profile-switch", "status", "--profiles", self.prof, "--agents-dir", self.d / "agents").stdout)
        self.assertEqual((self.d / "agents" / "builder.json").read_text(), '{\n  "model": "new/x",\n  "effort": "high",\n  "prompt": "keep me"\n}\n')

    def test_a_reader_that_has_gone_does_not_leave_it_half_applied(self):
        names = [f"agent{i}" for i in range(3)]
        for n in names:
            (self.d / "agents" / f"{n}.json").write_text('{"model": "old"}')
        self.prof.write_text(json.dumps({"profiles": {"stable": {n: {"model": "new/x"} for n in names}}}))
        with mock.patch.dict(os.environ, {"PYTHONUNBUFFERED": "1"}):  # each line goes out at once, as with many agents
            r = nobody_reads("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents")
            self.assertEqual((r.returncode, r.stderr), (0, ""))
            self.assertEqual([json.loads((self.d / "agents" / f"{n}.json").read_text())["model"] for n in names], ["new/x"] * 3)
            (self.d / "agents" / "zz.json").write_text("{bad")
            r = nobody_reads("profile-switch", "status", "--profiles", self.prof, "--agents-dir", self.d / "agents")
            self.assertEqual((r.returncode, r.stderr), (1, ""))

    def test_an_output_that_cannot_be_written_does_not_leave_it_half_applied(self):
        names = [f"agent{i}" for i in range(3)]
        for n in names:
            (self.d / "agents" / f"{n}.json").write_text('{"model": "old"}')
        self.prof.write_text(json.dumps({"profiles": {"stable": {n: {"model": "new/x"} for n in names}}}))
        with open(self.prof, "rb") as only_read:  # writing here fails, as it does on a full disk
            r = subprocess.run([sys.executable, str(BIN / "profile-switch"), "apply", "stable", "--profiles", str(self.prof), "--agents-dir",
                                str(self.d / "agents")], stdout=only_read, stderr=subprocess.PIPE, text=True)
        self.assertEqual((r.returncode, r.stderr[:24]), (1, "cannot write the output "))
        self.assertEqual([json.loads((self.d / "agents" / f"{n}.json").read_text())["model"] for n in names], ["new/x"] * 3)

    def test_profile_cannot_set_keys_other_than_model_and_effort(self):
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": {"model": "new/x", "prompt": "replaced"}}}}))
        r = run("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("stable.builder may only set model and effort", r.stderr)
        cur = json.loads((self.d / "agents" / "builder.json").read_text())
        self.assertEqual((cur["model"], cur["prompt"]), ("old", "keep me"))

    def test_model_and_effort_must_be_text(self):
        for bad in ({"model": None}, {"effort": 5}, {"model": "new/x", "effort": ["high"]}):
            with self.subTest(bad):
                self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": bad}}}))
                r = self.apply()
                self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("stable.builder: model and effort must be text", r.stderr)
                self.assertEqual(json.loads((self.d / "agents" / "builder.json").read_text())["model"], "old")

    def test_agents_with_spaces_accents_or_a_leading_underscore_are_changed(self):
        names = ["code reviewer", "revisión", "_base", "team:qa", "v1..2"]
        for n in names:
            (self.d / "agents" / f"{n}.json").write_text('{"model": "old"}')
        self.prof.write_text(json.dumps({"profiles": {"stable": {n: {"model": "new/x"} for n in names}}}))
        r = self.apply(env={**os.environ, "PYTHONIOENCODING": "ascii"})  # a console without accents must not stop it halfway
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("5 agent(s) updated", r.stdout)
        for n in names:
            self.assertEqual(json.loads((self.d / "agents" / f"{n}.json").read_text()), {"model": "new/x"}, n)

    def test_names_that_are_not_a_visible_file_of_the_folder_are_skipped(self):
        names = ["", ".hidden", "./builder", "../agents/builder", "x/../builder", str(self.d / "agents" / "builder"), "half \ud83d", "nul\0"]
        for n in ("", ".hidden"):
            (self.d / "agents" / f"{n}.json").write_text('{"model": "old"}')
        self.prof.write_text(json.dumps({"profiles": {"stable": {n: {"model": "new/x"} for n in names}}}))
        r = self.apply(env={**os.environ, "PYTHONIOENCODING": "utf-8:surrogateescape"})  # as with no language set, for example in cron
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("0 agent(s) updated", r.stdout)
        self.assertEqual(r.stdout.count("invalid agent name"), 8, r.stdout)

    def test_a_name_too_long_for_a_file_is_reported_without_traceback(self):
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": {"model": "new/x"}, "a b" * 200: {"model": "z"}}}}))
        r = self.apply()
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr); self.assertIn("nothing was changed", r.stderr)

    def test_unknown_profile_fails(self):
        r = run("profile-switch", "apply", "nope", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertNotEqual(r.returncode, 0); self.assertIn("unknown profile: nope (available: stable)", r.stderr)

    def test_apply_without_name_fails(self):
        r = run("profile-switch", "apply", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 2); self.assertIn("apply needs a profile NAME", r.stderr)
        self.assertNotIn("unknown profile", r.stderr)

    def test_missing_profiles_file_fails_cleanly(self):
        r = run("profile-switch", "status", "--profiles", self.d / "nope.json", "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("cannot read profiles file", r.stderr)

    def test_malformed_profiles_file_fails_cleanly(self):
        for text in ("{}", "{bad", '{"profiles": []}'):
            self.prof.write_text(text)
            r = run("profile-switch", "status", "--profiles", self.prof, "--agents-dir", self.d / "agents")
            self.assertEqual(r.returncode, 1, text); self.assertNotIn("Traceback", r.stderr)
            self.assertIn('profiles file must contain a "profiles" object', r.stderr)

    def test_profiles_file_with_a_byte_order_mark_is_read(self):
        self.prof.write_bytes(b"\xef\xbb\xbf" + self.prof.read_bytes())
        r = self.apply()
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("1 agent(s) updated", r.stdout)

    def test_missing_agents_dir_fails_for_status_and_apply(self):
        for args in (["status"], ["apply", "stable"]):
            r = run("profile-switch", *args, "--profiles", self.prof, "--agents-dir", self.d / "typo")
            self.assertEqual(r.returncode, 1); self.assertIn("agents dir not found", r.stderr)

    def test_status_reports_invalid_agent_json_and_continues(self):
        (self.d / "agents" / "aaa.json").write_text("{not json")
        r = run("profile-switch", "status", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("aaa: invalid JSON", r.stdout); self.assertIn("builder: model=old", r.stdout)

    def test_status_passes_over_hidden_files(self):
        (self.d / "agents" / "._builder.json").write_bytes(b"\0\5\x16\7\0\2\0\0Mac OS X\xff")  # macOS leaves these on exFAT and network disks
        r = run("profile-switch", "status", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 0, r.stdout); self.assertEqual(r.stdout, "builder: model=old effort=low matches=-\n")

    def test_unreadable_agent_file_is_reported_without_traceback(self):
        (self.d / "agents" / "folder.json").mkdir()
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": {"model": "new/x"}, "folder": {"model": "new/x"}}}}))
        r = run("profile-switch", "status", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("folder: cannot read", r.stdout); self.assertIn("builder: model=old", r.stdout)
        r = run("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("folder: cannot read", r.stderr); self.assertIn("nothing was changed", r.stderr)
        self.assertEqual(json.loads((self.d / "agents" / "builder.json").read_text())["model"], "old")

    def test_non_object_profile_entry_is_rejected(self):
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": "new/x"}}}))
        for args in (["status"], ["apply", "stable"]):
            r = run("profile-switch", *args, "--profiles", self.prof, "--agents-dir", self.d / "agents")
            self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
            self.assertIn("stable.builder must be an object", r.stderr)
        self.assertEqual(json.loads((self.d / "agents" / "builder.json").read_text())["model"], "old")

    def test_apply_keeps_non_ascii_text_readable(self):
        f = self.d / "agents" / "builder.json"
        f.write_text(json.dumps({"model": "old", "prompt": "revisá el código"}, ensure_ascii=False), encoding="utf-8")
        r = run("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents", env={"PYTHONIOENCODING": "ascii", "LC_ALL": "C"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("revisá el código", f.read_text(encoding="utf-8"))

    def apply(self, **kw):
        return subprocess.run([sys.executable, str(BIN / "profile-switch"), "apply", "stable", "--profiles", str(self.prof), "--agents-dir", str(self.d / "agents")], capture_output=True, text=True, **kw)

    def test_apply_keeps_half_an_escaped_emoji(self):
        f = self.d / "agents" / "builder.json"
        f.write_text('{"model": "old", "prompt": "go \\ud83d"}')
        r = self.apply()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(f.read_text()), {"model": "new/x", "prompt": "go \ud83d", "effort": "high"})

    @unittest.skipIf(os.name == "nt", "needs a file size limit")
    def test_a_failed_write_leaves_the_agent_file_as_it_was(self):
        import resource
        f = self.d / "agents" / "builder.json"
        before = json.dumps({"model": "old", "prompt": "keep me " * 1000}); f.write_text(before)
        for linked in (False, True):
            with self.subTest(linked=linked):
                if linked:
                    os.link(f, self.d / "other.json")
                r = self.apply(preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (len(before), len(before))))
                self.assertEqual(f.read_text(), before, "the agent file was cut short")
                self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr); self.assertIn("builder: cannot write", r.stderr)
                self.assertEqual([p.name for p in (self.d / "agents").iterdir()], ["builder.json"])

    @unittest.skipIf(os.name == "nt", "needs POSIX links and permissions")
    def test_apply_keeps_permissions_and_links(self):
        f = self.d / "agents" / "builder.json"; real = self.d / "real.json"; other = self.d / "other.json"
        f.rename(real); f.symlink_to(real); real.chmod(0o640)
        self.assertEqual(self.apply().returncode, 0)
        self.assertTrue(f.is_symlink()); self.assertEqual(real.stat().st_mode & 0o777, 0o640)
        self.assertEqual(json.loads(real.read_text())["model"], "new/x")
        real.write_text('{"model": "old"}'); os.link(real, other)
        self.assertEqual(self.apply().returncode, 0)
        self.assertEqual(json.loads(other.read_text())["model"], "new/x")

    @unittest.skipIf(os.name == "nt", "needs POSIX links")
    def test_agents_that_share_a_file_keep_every_change(self):
        f = self.d / "agents" / "builder.json"; twin = self.d / "agents" / "twin.json"
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": {"model": "new/x"}, "twin": {"effort": "high"}}}}))
        for link in (os.symlink, os.link):
            with self.subTest(link.__name__):
                f.write_text(json.dumps({"model": "old", "effort": "low"})); link(f, twin)
                r = self.apply(); twin.unlink()
                self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("2 agent(s) updated", r.stdout)
                self.assertEqual(json.loads(f.read_text()), {"model": "new/x", "effort": "high"})

    @unittest.skipIf(os.name == "nt", "needs POSIX groups")
    def test_apply_keeps_the_group(self):
        f = self.d / "agents" / "builder.json"; own = f.stat().st_gid
        others = [own + 1] if os.geteuid() == 0 else [g for g in os.getgroups() if g != own]
        if not others:
            self.skipTest("this user has only one group")
        os.chown(f, -1, others[0]); f.chmod(0o660)
        self.assertEqual(self.apply().returncode, 0)
        self.assertEqual((f.stat().st_gid, f.stat().st_mode & 0o777), (others[0], 0o660))
        self.assertEqual(json.loads(f.read_text())["model"], "new/x")

    def test_apply_keeps_extended_attributes(self):
        f = self.d / "agents" / "builder.json"
        if sys.platform == "darwin":
            subprocess.run(["/usr/bin/xattr", "-w", "user.note", "hello", str(f)], check=True)
            read = lambda: subprocess.run(["/usr/bin/xattr", "-p", "user.note", str(f)], capture_output=True).stdout.strip()
        elif hasattr(os, "setxattr"):
            try:
                os.setxattr(f, "user.note", b"hello")
            except OSError as exc:
                self.skipTest(f"no extended attributes here: {exc.strerror}")
            read = lambda: os.getxattr(f, "user.note") if "user.note" in os.listxattr(f) else None
        else:
            self.skipTest("no extended attributes on this system")
        self.assertEqual(self.apply().returncode, 0)
        self.assertEqual(read(), b"hello"); self.assertEqual(json.loads(f.read_text())["model"], "new/x")

    def test_apply_keeps_the_access_control_list(self):
        f = self.d / "agents" / "builder.json"
        if sys.platform == "darwin":
            subprocess.run(["/bin/chmod", "+a", "everyone allow read,write", str(f)], check=True)
            read = lambda: subprocess.run(["/bin/ls", "-le", str(f)], capture_output=True, text=True).stdout.splitlines()[1:]
        elif hasattr(os, "setxattr"):
            name, nobody = "system.posix_acl_access", 0xffffffff
            # version 2, then tag, permissions and id: owner rw, user 12345 rw, group r, mask rw, others none
            acl = struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *e) for e in ((1, 6, nobody), (2, 6, 12345), (4, 4, nobody), (16, 6, nobody), (32, 0, nobody)))
            try:
                os.setxattr(f, name, acl)
            except OSError as exc:
                self.skipTest(f"no access control lists here: {exc.strerror}")
            read = lambda: os.getxattr(f, name) if name in os.listxattr(f) else None
        else:
            self.skipTest("no access control lists on this system")
        before = read(); self.assertTrue(before)
        self.assertEqual(self.apply().returncode, 0)
        self.assertEqual(read(), before); self.assertEqual(json.loads(f.read_text())["model"], "new/x")

    def test_a_file_that_cannot_be_put_back_is_reported_as_damaged(self):
        m = load("profile-switch")
        class HalfWritten(io.FileIO):
            def write(self, content):
                super().write(content[:len(content) // 2])
                raise OSError(errno.ENOSPC, "No space left on device")
        broken = lambda path, mode="r": HalfWritten(path, "r+") if mode == "r+b" else open(path, mode)
        argv = ["profile-switch", "apply", "stable", "--profiles", str(self.prof), "--agents-dir", str(self.d / "agents")]
        with mock.patch.object(m, "open", broken, create=True), mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as stop:
                m.main()
        self.assertIn("builder: cannot write (No space left on device)", str(stop.exception))
        self.assertIn("could not be put back", str(stop.exception)); self.assertNotIn("not changed", str(stop.exception))

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "needs a user that file permissions stop")
    def test_apply_follows_the_permissions_of_the_file(self):
        f = self.d / "agents" / "builder.json"; before = f.read_text()
        f.chmod(0o444)
        r = self.apply()
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr); self.assertEqual(f.read_text(), before)
        f.chmod(0o644); f.parent.chmod(0o555)  # no new file fits in the folder, but this one can be written
        try:
            r = self.apply()
        finally:
            f.parent.chmod(0o755)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(json.loads(f.read_text())["model"], "new/x")

    def test_apply_writes_nothing_when_an_agent_file_is_invalid(self):
        (self.d / "agents" / "broken.json").write_text("{bad")
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": {"model": "new/x"}, "broken": {"model": "new/x"}}}}))
        r = run("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("broken: invalid JSON", r.stderr); self.assertIn("nothing was changed", r.stderr)
        self.assertEqual(json.loads((self.d / "agents" / "builder.json").read_text())["model"], "old")

    def test_agent_file_that_is_not_an_object_is_reported(self):
        (self.d / "agents" / "listy.json").write_text("[1, 2]")
        r = run("profile-switch", "status", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("listy: invalid JSON (not a JSON object)", r.stdout); self.assertIn("builder: model=old", r.stdout)
        self.prof.write_text(json.dumps({"profiles": {"stable": {"builder": {"model": "new/x"}, "listy": {"model": "new/x"}}}}))
        r = run("profile-switch", "apply", "stable", "--profiles", self.prof, "--agents-dir", self.d / "agents")
        self.assertEqual(r.returncode, 1); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("listy: invalid JSON (not a JSON object)", r.stderr); self.assertIn("nothing was changed", r.stderr)
        self.assertEqual(json.loads((self.d / "agents" / "builder.json").read_text())["model"], "old")

if __name__ == "__main__":
    unittest.main()
