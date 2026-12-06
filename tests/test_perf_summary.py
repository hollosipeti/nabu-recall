import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qa"))
from perf_summary import summarize, compare

class PerformanceSummaryTests(unittest.TestCase):
    def test_percentiles_and_usage(self):
        lines = [f"INFO NR_PERF stage=api_recall status=ok ms={n}" for n in range(1,21)]
        lines += ["NR_USAGE operation=recall input=100 output=20 reported=1",
                  "NR_USAGE operation=recall input=0 output=0 reported=0",
                  "NR_PERF stage=api_recall status=error ms=999"]
        report = summarize(lines)
        self.assertEqual(report["stages"]["api_recall/ok"]["median_ms"],10.5)
        self.assertEqual(report["stages"]["api_recall/ok"]["p95_ms"],19)
        self.assertEqual(report["usage"]["recall"],{"responses":2,"input":100,"output":20,"unreported":1})
        self.assertEqual(report["stages"]["api_recall/error"]["count"],1)

    def test_ignore_unrelated_and_compare(self):
        a = summarize(["secret transcript", "NR_PERF stage=secret ms=1",
                       "NR_PERF stage=assist_total ms=100"])
        b = summarize(["NR_PERF stage=assist_total ms=80"])
        self.assertEqual(len(a["stages"]),1)
        self.assertNotIn("secret",str(a))
        self.assertEqual(compare(a,b)["assist_total/unspecified"]["median_ms_delta_pct"],-20)
