"""Parser tests on real output saved in testdata/.  Run: python windows/scripts/test_parsers.py"""
import unittest
from pathlib import Path

from run_benchmarks import ab_problem, parse_ab, parse_sysbench

DATA = Path(__file__).parent / "testdata"


def read(name):
    return (DATA / name).read_text(encoding="utf-8")


def line_value(text, start):
    """Independent of the regular expressions: first word after the label."""
    return float(next(x for x in text.splitlines() if x.strip().startswith(start)).split(":", 1)[1].split()[0].rstrip("s"))


class Parsers(unittest.TestCase):
    def test_real_ab(self):
        for name in ("ab-vm.txt", "ab-container.txt"):
            text = read(name)
            r = parse_ab(text)
            means = [x for x in text.splitlines() if x.startswith("Time per request:")]
            self.assertEqual(len(means), 2)
            self.assertEqual(r["mean_ms"], float(means[0].split()[3]))      # the first line, not "across all"
            self.assertEqual(r["rps"], line_value(text, "Requests per second"))
            self.assertEqual(r["p95_ms"], float(next(x for x in text.splitlines() if x.strip().startswith("95%")).split()[1]))
            self.assertEqual((r["complete"], r["failed"], r["non_2xx"], r["length"]), (1000, 0, 0, 3480))
            self.assertEqual(ab_problem(r, 1000, 0), "")
            self.assertIn("complete", ab_problem(r, 5000, 0))

    def test_real_ab_refused(self):
        r = parse_ab(read("ab-refused.txt"))
        self.assertIsNone(r["rps"])
        self.assertIsNone(r["complete"])
        self.assertIn("exit code", ab_problem(r, 100, 1))
        self.assertIn("complete", ab_problem(r, 100, 0))

    def test_ab_failures_are_seen(self):
        text = read("ab-vm.txt")        # real output with one line changed
        failed = text.replace("Failed requests:        0", "Failed requests:        7")
        self.assertNotEqual(failed, text)
        self.assertEqual(ab_problem(parse_ab(failed), 1000, 0), "failed=7.0")
        non2xx = text.replace("Total transferred:", "Non-2xx responses:      3\nTotal transferred:")
        self.assertEqual(ab_problem(parse_ab(non2xx), 1000, 0), "non-2xx=3.0")
        short = text.replace("Document Length:        3480", "Document Length:        162")
        self.assertEqual(ab_problem(parse_ab(short), 1000, 0), "document length=162.0")
        self.assertIn("killed", ab_problem(parse_ab(""), 1000, "killed after 300 s"))

    def test_real_sysbench(self):
        for name in ("sysbench-vm.txt", "sysbench-container.txt"):
            text = read(name)
            r = parse_sysbench(text)
            self.assertEqual(r["events_per_s"], line_value(text, "events per second"))
            self.assertEqual(r["total_time_s"], line_value(text, "total time"))
        self.assertIsNone(parse_sysbench("")["events_per_s"])


if __name__ == "__main__":
    unittest.main()
