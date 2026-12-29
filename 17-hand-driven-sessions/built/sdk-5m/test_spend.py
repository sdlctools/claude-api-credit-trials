import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEND = HERE / "spend.py"


def stream(cost):
    return [{"type": "system"}, {"type": "result", "total_cost_usd": cost}]


def summary(cost):
    return {"name": "X", "result": {"total_cost_usd": cost}}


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
            path.write_text(json.dumps(content), encoding="utf-8")
        return path

    def run_spend(self, *args):
        return subprocess.run(
            [sys.executable, str(SPEND), *map(str, args or (self.dir,))],
            capture_output=True, text=True,
        )

    def rows(self, proc):
        return [line.split() for line in proc.stdout.splitlines()]

    def test_both_formats_sorted_with_total(self):
        self.put("b/two.json", summary(0.5))
        self.put("a/one.json", stream(0.25))
        p = self.run_spend()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.rows(p), [
            ["a/one.json", "$0.2500"], ["b/two.json", "$0.5000"],
            ["total", "$0.7500"]])
        self.assertEqual(p.stderr, "")

    def test_last_result_event_wins_even_if_not_last_element(self):
        self.put("a.json", stream(1) + stream(2) + [{"type": "system"}])
        self.assertEqual(self.rows(self.run_spend())[0], ["a.json", "$2.0000"])

    def test_total_uses_unrounded_costs(self):
        for n in "abc":
            self.put(n + ".json", summary(0.00004))
        self.assertEqual(self.rows(self.run_spend())[-1], ["total", "$0.0001"])

    def test_zero_is_a_cost(self):
        self.put("a.json", summary(0))
        p = self.run_spend()
        self.assertEqual(p.returncode, 0)
        self.assertEqual(self.rows(p)[0], ["a.json", "$0.0000"])

    def test_bad_files_are_named_and_skipped(self):
        bad = {
            "broken.json": b"{", "binary.json": b"\xff\xfe\x00",
            "deep.json": b"[" * 200000,
            "nocost.json": {"result": {}}, "noresult.json": [{"type": "system"}],
            "nullresult.json": {"result": None}, "scalar.json": 7,
            "empty.json": [], "oddlist.json": [1, None],
            "null.json": summary(None), "bool.json": summary(True),
            "text.json": summary("0.1"), "negative.json": summary(-1),
            "nan.json": summary(float("nan")), "inf.json": stream(float("inf")),
            "huge.json": summary(10 ** 400),
        }
        for name, content in bad.items():
            self.put(name, content)
        self.put("good.json", summary(0.1))
        p = self.run_spend()
        self.assertEqual(p.returncode, 4, p.stderr)
        self.assertEqual(self.rows(p), [["good.json", "$0.1000"], ["total", "$0.1000"]])
        self.assertEqual(len(p.stderr.splitlines()), len(bad), p.stderr)
        for name in bad:
            self.assertIn(name, p.stderr)

    def test_unopenable_file_is_skipped(self):
        os.symlink(self.dir / "gone", self.dir / "dangling.json")
        self.put("good.json", summary(0.1))
        p = self.run_spend()
        self.assertEqual(p.returncode, 4, p.stderr)
        self.assertEqual(self.rows(p), [["good.json", "$0.1000"], ["total", "$0.1000"]])
        self.assertIn("dangling.json", p.stderr)

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs permission checks")
    def test_locked_subfolder_and_file_are_reported(self):
        self.put("good.json", summary(0.1))
        sub = self.put("locked/x.json", summary(1)).parent
        secret = self.put("secret.json", summary(1))
        self.addCleanup(sub.chmod, 0o700)
        sub.chmod(0)
        secret.chmod(0)
        p = self.run_spend()
        self.assertEqual(p.returncode, 4, p.stderr)
        self.assertEqual(self.rows(p)[-1], ["total", "$0.1000"])
        self.assertIn("skipped locked:", p.stderr)
        self.assertIn("skipped secret.json:", p.stderr)

    def test_folder_named_like_a_file_is_not_a_skip(self):
        self.put("dir.json/x.json", summary(0.1))
        p = self.run_spend()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.rows(p)[0], ["dir.json/x.json", "$0.1000"])

    def test_unprintable_file_name_does_not_crash(self):
        self.put("caf\u00e9.json", summary(0.1))
        p = subprocess.run([sys.executable, str(SPEND), str(self.dir)],
                           env={**os.environ, "PYTHONIOENCODING": "ascii:strict"},
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.rows(p)[-1], ["total", "$0.1000"])

    def assert_nothing(self, p):
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertEqual(p.stdout, "")
        self.assertTrue(p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_empty_folder_exits_3(self):
        self.assert_nothing(self.run_spend())

    def test_missing_folder_exits_3(self):
        self.assert_nothing(self.run_spend(self.dir / "missing"))

    def test_only_bad_files_exits_3(self):
        self.put("broken.json", b"{")
        self.put("nocost.json", {"result": {}})
        p = self.run_spend()
        self.assert_nothing(p)
        self.assertIn("broken.json", p.stderr)
        self.assertIn("nocost.json", p.stderr)

    def run_json(self, *args, code=0):
        p = self.run_spend("--json", *(args or (self.dir,)))
        self.assertEqual(p.returncode, code, p.stderr)
        return json.loads(p.stdout), p

    def test_json_both_formats(self):
        a, b = stream(0.3), summary(0.5)
        a[-1]["modelUsage"] = {"m1": {"costUSD": 0.1}, "m2": {"costUSD": 0.2}}
        b["result"]["model_usage"] = {"m1": {"costUSD": 0.5}}
        self.put("a.json", a)
        self.put("b.json", b)
        out, p = self.run_json()
        self.assertEqual(out, {
            "total_usd": 0.8,
            "runs": [{"file": "a.json", "cost_usd": 0.3},
                     {"file": "b.json", "cost_usd": 0.5}],
            "by_model": {"m1": 0.6, "m2": 0.2}})
        self.assertEqual(p.stderr, "")

    def test_json_missing_or_bad_breakdown_is_unknown(self):
        breakdowns = [None, {}, [], {"m": None}, {"m": {}},
                      {"m": {"costUSD": 1}, "n": {"costUSD": "x"}}]
        for i, usage in enumerate(breakdowns):
            run = summary(1)
            run["result"]["model_usage"] = usage
            self.put(f"{i}.json", run)
        out, _ = self.run_json()
        self.assertEqual(out["by_model"], {"unknown": len(breakdowns)})

    def test_json_skips_bad_files_on_stderr(self):
        self.put("bad.json", b"{")
        self.put("good.json", summary(1))
        out, p = self.run_json(code=4)
        self.assertEqual(out["total_usd"], 1)
        self.assertEqual([r["file"] for r in out["runs"]], ["good.json"])
        self.assertIn("bad.json", p.stderr)

    def test_json_nothing_readable_exits_3(self):
        self.assert_nothing(self.run_spend("--json", self.dir))

    @unittest.skipUnless((HERE / "data").is_dir(), "no data folder")
    def test_json_real_data_models_add_up(self):
        out, _ = self.run_json(HERE / "data")
        self.assertEqual(len(out["runs"]), 16)
        self.assertAlmostEqual(out["total_usd"], 0.864202, places=6)
        self.assertAlmostEqual(sum(out["by_model"].values()), out["total_usd"], places=8)
        self.assertNotIn("unknown", out["by_model"])

    def test_no_argument_is_usage_error(self):
        p = subprocess.run([sys.executable, str(SPEND)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)

    @unittest.skipUnless((HERE / "data").is_dir(), "no data folder")
    def test_real_data(self):
        p = self.run_spend(HERE / "data")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, "")
        rows = self.rows(p)
        self.assertEqual(len(rows), 17)
        self.assertIn(["trial-02/A-ok.json", "$0.0162"], rows)
        self.assertIn(["trial-08/B-summary.json", "$0.0443"], rows)
        # Sum of the total_cost_usd values, worked out separately from spend.py.
        self.assertEqual(rows[-1], ["total", "$0.8642"])


if __name__ == "__main__":
    unittest.main()
