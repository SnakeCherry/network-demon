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
