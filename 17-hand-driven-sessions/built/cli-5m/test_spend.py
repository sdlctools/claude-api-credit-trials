import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def transcript(cost):
    return [{"type": "system"}, {"type": "result", "total_cost_usd": cost}]


def summary(cost):
    return {"name": "B", "result": {"total_cost_usd": cost}}


class SpendTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def put(self, name, content):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(json.dumps(content))
        return path

    def run_spend(self, *args, env=None):
        return subprocess.run(
            [sys.executable, str(HERE / "spend.py"), *map(str, args)],
            capture_output=True, text=True, env={**os.environ, **(env or {})})

    def rows(self, proc):
        return [line.split() for line in proc.stdout.splitlines()]

    def test_both_formats_and_total(self):
        self.put("t2/a.json", transcript(0.5))
        self.put("t8/b.json", summary(0.25))
        p = self.run_spend(self.dir)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(self.rows(p), [
            ["t2/a.json", "$0.5000"], ["t8/b.json", "$0.2500"],
            ["total", "$0.7500"]])
        self.assertEqual(p.stderr, "")

    def test_total_uses_unrounded_costs(self):
        for name in "abc":
            self.put(name + ".json", summary(0.00004))
        self.assertEqual(self.rows(self.run_spend(self.dir))[-1],
                         ["total", "$0.0001"])

    def test_last_result_event_wins(self):
        self.put("a.json", transcript(1) + transcript(2) + [{"type": "system"}])
        self.assertEqual(self.rows(self.run_spend(self.dir))[0],
                         ["a.json", "$2.0000"])

    def test_zero_is_a_cost(self):
        self.put("a.json", summary(0))
        p = self.run_spend(self.dir)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(self.rows(p)[0], ["a.json", "$0.0000"])

    def test_bad_files_are_named_and_skipped(self):
        self.put("good.json", summary(1))
        bad = {
            "broken.json": b'[{"type":',
            "binary.json": b"\xff\xfe\x00\x81",
            "deep.json": b"[" * 200000,
            "notes.txt": b"hello",
            "nocost.json": {"result": {}},
            "noresult.json": [{"type": "system"}],
            "number.json": 7,
            "listresult.json": {"result": []},
            "null.json": summary(None),
            "string.json": summary("1.5"),
            "bool.json": transcript(True),
            "nan.json": summary(float("nan")),
            "huge.json": summary(10 ** 400),
        }
        for name, content in bad.items():
            self.put(name, content)
        p = self.run_spend(self.dir)
        self.assertEqual(p.returncode, 4, p.stderr)
        self.assertEqual(self.rows(p),
                         [["good.json", "$1.0000"], ["total", "$1.0000"]])
        lines = p.stderr.splitlines()
        self.assertEqual(len(lines), len(bad), p.stderr)
        for name in bad:
            self.assertEqual(sum(name in line for line in lines), 1, name)

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0,
                     "needs enforced file permissions")
    def test_unreadable_file_is_skipped(self):
        self.put("good.json", summary(1))
        self.put("locked.json", summary(1)).chmod(0)
        p = self.run_spend(self.dir)
        self.assertEqual(p.returncode, 4)
        self.assertIn("locked.json", p.stderr)
        self.assertEqual(self.rows(p)[-1], ["total", "$1.0000"])

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0,
                     "needs enforced file permissions")
    def test_unreadable_subfolder_exits_4(self):
        self.put("good.json", summary(1))
        locked = self.put("locked/a.json", summary(1)).parent
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)
        p = self.run_spend(self.dir)
        self.assertEqual(p.returncode, 4)
        self.assertIn("locked", p.stderr)
        self.assertEqual(self.rows(p)[-1], ["total", "$1.0000"])

    @unittest.skipIf(os.name != "posix", "needs symlinks")
    def test_symlinked_folder_is_skipped_not_ignored(self):
        self.put("runs/good.json", summary(1))
        (self.dir / "link").symlink_to(self.dir / "runs")
        p = self.run_spend(self.dir)
        self.assertEqual(p.returncode, 4)
        self.assertIn("link", p.stderr)
        self.assertEqual(self.rows(p)[-1], ["total", "$1.0000"])

    def test_unprintable_file_name_does_not_crash(self):
        self.put("\u00e9.json", summary(1))
        p = self.run_spend(self.dir, env={"PYTHONIOENCODING": "ascii"})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.rows(p)[0], ["\\xe9.json", "$1.0000"])

    def test_hidden_files_and_folders_ignored(self):
        self.put("a.json", summary(1))
        self.put(".hidden.json", summary(1))
        self.put(".git/x.json", summary(1))
        p = self.run_spend(self.dir)
        self.assertEqual(self.rows(p)[-1], ["total", "$1.0000"])
        self.assertEqual(p.stderr, "")

    def test_exit_3_when_nothing_has_a_cost(self):
        for case in ("empty", "missing", "only bad"):
            with self.subTest(case):
                target = self.dir
                if case == "missing":
                    target = self.dir / "nope"
                elif case == "only bad":
                    self.put("bad.json", b"{")
                p = self.run_spend(target)
                self.assertEqual(p.returncode, 3)
                self.assertEqual(p.stdout, "")
                self.assertTrue(p.stderr)

    def run_json(self, *args, code=0):
        p = self.run_spend("--json", *args)
        self.assertEqual(p.returncode, code, p.stderr)
        return json.loads(p.stdout), p.stderr

    def test_json_both_formats(self):
        self.put("a.json", [{"type": "result", "total_cost_usd": 0.5,
                             "modelUsage": {"opus": {"costUSD": 0.5}}}])
        self.put("b.json", {"result": {
            "total_cost_usd": 0.75,
            "model_usage": {"opus": {"costUSD": 0.5},
                            "haiku": {"costUSD": 0.25}}}})
        out, err = self.run_json(self.dir)
        self.assertEqual(out, {
            "total_usd": 1.25,
            "runs": [{"file": "a.json", "cost_usd": 0.5},
                     {"file": "b.json", "cost_usd": 0.75}],
            "by_model": {"haiku": 0.25, "opus": 1.0}})
        self.assertEqual(err, "")

    def test_json_warns_when_models_do_not_add_up(self):
        self.put("nomodels.json", summary(1))
        self.put("oddmodels.json", {"result": {
            "total_cost_usd": 1, "model_usage": ["opus"]}})
        self.put("partial.json", {"result": {
            "total_cost_usd": 1,
            "model_usage": {"opus": {"costUSD": 0.25}, "x": {}, "y": 3}}})
        out, err = self.run_json(self.dir)
        self.assertEqual(out["total_usd"], 3)
        self.assertEqual(out["by_model"], {"opus": 0.25})
        self.assertEqual(len(err.splitlines()), 3)
        for name in ("nomodels.json", "oddmodels.json", "partial.json"):
            self.assertIn(name, err)
        # The plain listing does not use the breakdown, so it stays quiet.
        self.assertEqual(self.run_spend(self.dir).stderr, "")

    def test_json_skips_bad_files(self):
        self.put("bad.json", b"{")
        self.put("good.json", {"result": {
            "total_cost_usd": 1, "model_usage": {"m": {"costUSD": 1}}}})
        out, err = self.run_json(self.dir, code=4)
        self.assertEqual(len(out["runs"]), 1)
        self.assertIn("bad.json", err)

    def test_json_exit_3_prints_nothing(self):
        p = self.run_spend("--json", self.dir)
        self.assertEqual((p.returncode, p.stdout), (3, ""))

    @unittest.skipUnless((HERE / "data").is_dir(), "no data folder")
    def test_json_real_data(self):
        out, err = self.run_json(HERE / "data")
        self.assertEqual(err, "")
        self.assertEqual(len(out["runs"]), 16)
        self.assertAlmostEqual(out["total_usd"], 0.8642024)
        self.assertAlmostEqual(sum(out["by_model"].values()), 0.8642024)

    def test_missing_argument_is_usage_error(self):
        self.assertEqual(self.run_spend().returncode, 2)

    @unittest.skipUnless((HERE / "data").is_dir(), "no data folder")
    def test_real_data(self):
        p = self.run_spend(HERE / "data")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stderr, "")
        self.assertEqual(len(self.rows(p)), 17)
        self.assertEqual(self.rows(p)[-1], ["total", "$0.8642"])


if __name__ == "__main__":
    unittest.main()
