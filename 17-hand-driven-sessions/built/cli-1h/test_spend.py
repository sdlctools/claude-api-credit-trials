import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "spend.py"


def transcript(cost):
    return [
        {"type": "system", "subtype": "init"},
        {"type": "assistant", "message": {}},
        {"type": "result", "total_cost_usd": cost},
    ]


def summary(cost):
    return {"name": "B", "wall_s": 1.5, "result": {"total_cost_usd": cost}}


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

    def run_spend(self, *args):
        done = subprocess.run(
            [sys.executable, str(SCRIPT), *(args or [str(self.dir)])],
            capture_output=True, text=True, timeout=20,
        )
        self.assertNotIn("Traceback", done.stderr)
        return done

    def rows(self, done):
        return [line.split() for line in done.stdout.splitlines()]

    def assert_skipped(self, name, content):
        self.put("good.json", transcript(0.5))
        self.put(name, content)
        done = self.run_spend()
        self.assertEqual(done.returncode, 4)
        self.assertEqual(self.rows(done), [["good.json", "$0.5000"], ["total", "$0.5000"]])
        self.assertEqual(len(done.stderr.splitlines()), 1)
        self.assertIn(name, done.stderr)

    def test_both_formats_in_nested_folders_sorted_with_total(self):
        self.put("t2/b.json", summary(0.25))
        self.put("t1/a.json", transcript(0.1))
        self.put("t1/notes.txt", b"ignored")
        done = self.run_spend()
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stderr, "")
        self.assertEqual(self.rows(done), [
            [os.path.join("t1", "a.json"), "$0.1000"],
            [os.path.join("t2", "b.json"), "$0.2500"],
            ["total", "$0.3500"],
        ])

    def test_last_result_event_wins(self):
        self.put("a.json", transcript(0.1) + transcript(0.3))
        self.assertEqual(self.rows(self.run_spend())[-1], ["total", "$0.3000"])

    def test_total_uses_unrounded_costs(self):
        for name in ("a.json", "b.json", "c.json"):
            self.put(name, transcript(0.00004))
        self.assertEqual(self.rows(self.run_spend())[-1], ["total", "$0.0001"])

    def test_zero_is_a_cost(self):
        self.put("a.json", transcript(0))
        done = self.run_spend()
        self.assertEqual(done.returncode, 0)
        self.assertEqual(self.rows(done), [["a.json", "$0.0000"], ["total", "$0.0000"]])

    def test_broken_json_is_skipped(self):
        self.assert_skipped("bad.json", b'{"result": ')

    def test_invalid_utf8_is_skipped(self):
        self.assert_skipped("bad.json", b'"\xff\xfe\xfa"')

    def test_too_deeply_nested_json_is_skipped(self):
        self.assert_skipped("bad.json", b"[" * 200000)

    def test_file_that_cannot_be_opened_is_skipped(self):
        # A dangling link fails to open even when the tests run as root.
        self.put("good.json", transcript(0.5))
        (self.dir / "gone.json").symlink_to(self.dir / "nowhere")
        done = self.run_spend()
        self.assertEqual(done.returncode, 4)
        self.assertIn("gone.json", done.stderr)
        self.assertEqual(self.rows(done)[-1], ["total", "$0.5000"])

    @unittest.skipIf(os.geteuid() == 0, "root can open any folder")
    def test_subfolder_that_cannot_be_opened_exits_4(self):
        self.put("good.json", transcript(0.5))
        self.put("locked/a.json", transcript(0.5))
        locked = self.dir / "locked"
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)
        done = self.run_spend()
        self.assertEqual(done.returncode, 4)
        self.assertIn("locked", done.stderr)
        self.assertEqual(self.rows(done)[-1], ["total", "$0.5000"])

    def test_link_to_folder_outside_is_named_and_exits_4(self):
        self.put("in/good.json", transcript(0.5))
        self.put("out/other.json", transcript(0.5))
        (self.dir / "in" / "linked").symlink_to(self.dir / "out")
        done = self.run_spend(str(self.dir / "in"))
        self.assertEqual(done.returncode, 4)
        self.assertIn("linked", done.stderr)
        self.assertEqual(self.rows(done)[-1], ["total", "$0.5000"])

    def test_link_to_folder_inside_is_not_counted_twice(self):
        self.put("t1/good.json", transcript(0.5))
        (self.dir / "latest").symlink_to(self.dir / "t1")
        done = self.run_spend()
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stderr, "")
        self.assertEqual(self.rows(done)[-1], ["total", "$0.5000"])

    def test_no_usable_cost_is_skipped(self):
        cases = {
            "no result event": [{"type": "system"}],
            "result without cost": [{"type": "result"}],
            "non-object events": [1, None, "x"],
            "empty array": [],
            "empty object": {},
            "result not an object": {"result": "done"},
            "scalar": 7,
            "null": summary(None),
            "text": summary("0.5"),
            "boolean": summary(True),
            "NaN": summary(float("nan")),
            "infinity": summary(float("inf")),
            "integer beyond float range": summary(10 ** 400),
        }
        for label, content in cases.items():
            with self.subTest(label):
                self.assert_skipped("nocost.json", content)

    def test_exit_3_when_nothing_is_priced(self):
        self.put("bad.json", b"{")
        self.put("nocost.json", {})
        done = self.run_spend()
        self.assertEqual(done.returncode, 3)
        self.assertEqual(done.stdout, "")
        self.assertIn("bad.json", done.stderr)
        self.assertIn("nocost.json", done.stderr)

    def test_exit_3_for_empty_or_missing_folder(self):
        for folder in (self.dir, self.dir / "missing"):
            with self.subTest(folder=folder.name):
                done = self.run_spend(str(folder))
                self.assertEqual(done.returncode, 3)
                self.assertEqual(done.stdout, "")
                self.assertTrue(done.stderr)

    def test_json_combines_both_formats(self):
        a = transcript(0.3)
        a[-1]["modelUsage"] = {"opus": {"costUSD": 0.3}}
        b = summary(0.25)
        b["result"]["model_usage"] = {"opus": {"costUSD": 0.2}, "haiku": {"costUSD": 0.05}}
        self.put("a.json", a)
        self.put("t/b.json", b)
        done = self.run_spend("--json", str(self.dir))
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stderr, "")
        out = json.loads(done.stdout)
        self.assertEqual(set(out), {"total_usd", "runs", "by_model"})
        self.assertAlmostEqual(out["total_usd"], 0.55)
        self.assertEqual(out["runs"], [
            {"file": "a.json", "cost_usd": 0.3},
            {"file": os.path.join("t", "b.json"), "cost_usd": 0.25},
        ])
        self.assertEqual(set(out["by_model"]), {"opus", "haiku"})
        self.assertAlmostEqual(out["by_model"]["opus"], 0.5)
        self.assertAlmostEqual(out["by_model"]["haiku"], 0.05)

    def test_json_names_runs_whose_model_split_is_unusable(self):
        for split in (None, {}, "x", {"opus": 1}, {"opus": {}}, {"opus": {"costUSD": None}}):
            with self.subTest(split=split):
                run = transcript(0.3)
                run[-1]["modelUsage"] = split
                self.put("a.json", run)
                done = self.run_spend("--json", str(self.dir))
                self.assertEqual(done.returncode, 0)
                self.assertIn("a.json", done.stderr)
                out = json.loads(done.stdout)
                self.assertEqual(out["total_usd"], 0.3)
                self.assertEqual(out["by_model"], {})

    def test_json_skips_bad_files_and_keeps_stdout_valid(self):
        self.put("a.json", summary(0.5))
        self.put("bad.json", b"{")
        done = self.run_spend("--json", str(self.dir))
        self.assertEqual(done.returncode, 4)
        self.assertIn("bad.json", done.stderr)
        self.assertEqual([r["file"] for r in json.loads(done.stdout)["runs"]], ["a.json"])

    def test_json_exits_3_when_nothing_is_priced(self):
        done = self.run_spend("--json", str(self.dir))
        self.assertEqual(done.returncode, 3)
        self.assertEqual(done.stdout, "")

    def test_wrong_usage_exits_2(self):
        self.assertEqual(self.run_spend("a", "b").returncode, 2)


if __name__ == "__main__":
    unittest.main()
