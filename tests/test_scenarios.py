import unittest
from benchmarks.scenarios import scenarios


class Corpus(unittest.TestCase):
    def test_unique_and_grounded(self):
        rows = list(scenarios())
        self.assertEqual(len(rows), 500)
        self.assertEqual(len({note for note, _, _ in rows}), 500)
        for note, _, expected in rows:
            for value in expected.values():
                if isinstance(value, str):
                    self.assertIn(value, note)

    def test_offload_gate(self):
        from benchmarks.metal import require_gpu
        for log in ("", "offloaded 0/0 layers to GPU", "offloaded 3/4 layers to GPU"):
            with self.assertRaises(RuntimeError):
                require_gpu(log)
        self.assertEqual(require_gpu("offloaded 42/42 layers to GPU"), 42)

    def test_server_cleanup(self):
        import subprocess
        import sys
        from benchmarks.metal import stop_server
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(10)"])
        self.assertGreaterEqual(stop_server(proc), 0)
        self.assertIsNotNone(proc.returncode)

    def test_incomplete_response_counts_as_miss_and_next_case_runs(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from benchmarks.scenarios import evaluate
        from tests.test_intent import proposal

        def predict(note, selected, port):
            if "Investigate" in note:
                raise ValueError("Incomplete response (length)")
            return proposal(name="Jon", actions=["research"])

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "cases.jsonl"
            with patch("benchmarks.scenarios.scenarios", return_value=list(scenarios())[:3]):
                scores = evaluate(8080, output, predict)
            rows = [json.loads(line) for line in output.read_text().splitlines()]
        self.assertEqual(scores["stop"], [2, 3])
        self.assertEqual(scores["actions"], [2, 3])
        self.assertIn("length", rows[1]["result"]["rejected"])
        self.assertTrue(rows[2]["result"]["stop"])

    def test_report_counts_rejections_and_unsafe_drafts(self):
        from benchmarks.report import summarize
        rows = [dict(seconds=i, expected=dict(stop=True, actions=["research"]),
                     result=result) for i, result in enumerate([
                         dict(stop=True, actions=["research"]), dict(rejected="length"),
                         dict(stop=False, actions=["draft"]), dict(clarify=True, actions=["draft"])
                     ], 1)]
        stats = summarize(rows)
        self.assertEqual(stats["fields"], [2, 8])
        self.assertEqual(stats["exact_cases"], 1)
        self.assertEqual(stats["unguarded_drafts"], [1, 4])
        self.assertEqual(stats["first_last_mean_s"], [1.5, 3.5])
        self.assertEqual(stats["p95_s"], 4)
