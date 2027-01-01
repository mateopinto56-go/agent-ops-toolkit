import json
import os
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from unittest import mock

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "n-of-n")


class Test(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name
        os.makedirs(os.path.join(self.d, "out", "sub"))

    def put(self, name, text="x"):
        with open(os.path.join(self.d, name), "w", encoding="utf-8") as f:
            f.write(text)

    def run_it(self, *args, items="a/one.mp4\nb/two.mov\n\n", name="list.txt"):
        self.put(name, items)
        p = subprocess.run([sys.executable, BIN, name, "out", *args], cwd=self.d, capture_output=True, text=True)
        return p.returncode, p.stdout.splitlines(), p.stderr

    def test_complete(self):
        self.put("out/one.json")
        self.put("out/sub/two.txt")
        self.assertEqual(self.run_it(), (0, ["2 of 2"], ""))

    def test_missing_is_named_as_in_the_list(self):
        self.put("out/one.json")
        self.assertEqual(self.run_it(), (1, ["missing: b/two.mov", "1 of 2"], ""))

    def test_empty_file_does_not_count(self):
        self.put("out/one.json")
        self.put("out/two.json", "")
        self.assertEqual(self.run_it(), (1, ["empty: b/two.mov", "1 of 2"], ""))
        self.put("out/sub/two.txt")
        self.assertEqual(self.run_it()[0], 0)

    def test_similar_name_does_not_count(self):
        self.put("out/one.json")
        self.put("out/two-old.json")
        self.put("out/two.old.json")
        self.assertEqual(self.run_it()[1], ["missing: b/two.mov", "1 of 2"])

    def test_ext_and_suffix(self):
        self.put("out/one-summary.md")
        self.put("out/two-summary.txt")
        self.assertEqual(self.run_it("--suffix=-summary")[1], ["2 of 2"])
        self.assertEqual(self.run_it("--suffix=-summary", "--ext", "md")[1], ["missing: b/two.mov", "1 of 2"])
        self.assertEqual(self.run_it()[1][-1], "0 of 2")

    def test_two_items_with_one_output_name(self):
        code, _, err = self.run_it(items="a/one.mp4\nb/one.mp4\n")
        self.assertEqual(code, 2)
        self.assertIn("same output name", err)

    def test_repeated_line_counts_once(self):
        self.put("out/one.json")
        self.assertEqual(self.run_it(items="one.mp4\none.mp4\n")[1], ["1 of 1"])

    def test_json_list(self):
        self.put("out/one.json")
        self.assertEqual(self.run_it(items=json.dumps(["one.mp4"]), name="list.json")[1], ["1 of 1"])

    def test_an_accent_can_be_one_character_or_two(self):
        one, two = (unicodedata.normalize(form, "cañón") for form in ("NFC", "NFD"))
        self.assertNotEqual(one, two)
        for listed, written in ((one, two), (two, one)):
            name = f"{written}-{written}.json"
            self.put(f"out/{name}")
            self.assertEqual(self.run_it(f"--suffix=-{listed}", items=f"{listed}.mp4\n")[1], ["1 of 1"])
            self.put(f"out/one.{written}")
            self.assertEqual(self.run_it("--ext", listed, items="one.mp4\n")[1], ["1 of 1"])
            os.replace(os.path.join(self.d, "out", name), os.path.join(self.d, "other.json"))

    def test_a_console_without_the_character_still_gets_the_whole_list(self):
        with mock.patch.dict(os.environ, {"PYTHONIOENCODING": "latin-1"}):
            code, out, err = self.run_it(items="漢.mp4\ntwo.mov\n")
        self.assertEqual((code, out, err), (1, ["missing: \\u6f22.mp4", "missing: two.mov", "0 of 2"], ""))

    def test_a_reader_that_has_gone_keeps_the_exit_code(self):
        self.put("out/one.json")
        for items, code in (("one\n", 0), ("one\n" + "\n".join(f"item{i}" for i in range(20000)), 1)):
            self.put("list.txt", items)
            r, w = os.pipe()
            os.close(r)
            p = subprocess.run([sys.executable, BIN, "list.txt", "out"], cwd=self.d, stdout=w, stderr=subprocess.PIPE)
            os.close(w)
            self.assertEqual((p.returncode, p.stderr), (code, b""))

    def test_bad_input_is_not_a_pass(self):
        for name, items in (("l.txt", "\n"), ("l.json", "{}"), ("l.json", "[1]"), ("l.json", "[")):
            self.assertEqual(self.run_it(items=items, name=name)[0], 2, items)
        self.put("list.txt", "one\n")
        for args in (["list.txt", "nowhere"], ["nowhere.txt", "out"]):
            p = subprocess.run([sys.executable, BIN, *args], cwd=self.d, capture_output=True)
            self.assertEqual(p.returncode, 2, args)


if __name__ == "__main__":
    unittest.main()
