"""Bounded APP measurements, no external calls or database."""
import math
import statistics
import timeit
import unittest
from performance import Performance, SAMPLE_LIMIT, STAGES, ROUTES


class PerformanceTests(unittest.TestCase):
    def test_empty_is_not_zero_latency(self):
        snapshot = Performance().snapshot()
        self.assertEqual(set(snapshot["stages"]), set(STAGES))
        self.assertEqual(set(snapshot["routes"]), set(ROUTES))
        for row in snapshot["stages"].values():
            self.assertEqual(row["count"],0)
            self.assertEqual(row["samples"],0)
            self.assertIsNone(row["p95"])
            self.assertIsNone(row["median"])

    def test_lifetime_counts_recent_window_and_nearest_rank(self):
        metrics = Performance()
        for i in range(600):
            metrics.record("recall_total", float(i), "error" if i == 0 else "returned")
        result = metrics.snapshot()["stages"]["recall_total"]
        self.assertEqual(result["count"],600)
        self.assertEqual(result["errors"],1)
        self.assertEqual(result["samples"],SAMPLE_LIMIT)
        self.assertEqual(result["median"],343.5)
        self.assertEqual(result["p95"],574)
        self.assertEqual(result["max"],599)
        self.assertEqual(result["mean"],343.5)

    def test_invalid_inputs_cannot_expand_or_corrupt_metrics(self):
        metrics = Performance()
        for value in (float("nan"),float("inf"),-1,"private text",None):
            metrics.record("recall_total",value,"returned")
        metrics.record("untrusted private string",12,"error")
        metrics.route("untrusted private string")
        metrics.route("live_skip")
        snapshot = metrics.snapshot()
        self.assertEqual(snapshot["stages"]["recall_total"]["count"],0)
        self.assertEqual(snapshot["routes"]["live_skip"],1)
        self.assertNotIn("untrusted",repr(snapshot))
        snapshot["routes"]["live_skip"] = 100
        self.assertEqual(metrics.snapshot()["routes"]["live_skip"],1)

    def test_all_stages_remain_bounded_and_report_local_overhead(self):
        metrics = Performance()
        for stage in STAGES:
            for _ in range(SAMPLE_LIMIT+1):
                metrics.record(stage,1.0,"ok")
        self.assertEqual(sum(row["samples"] for row in metrics.snapshot()["stages"].values()),
                         len(STAGES)*SAMPLE_LIMIT)
        # Report indicative microbenchmark, not a flaky wall-time assertion.
        n = 100000
        timings = timeit.repeat(lambda: metrics.record("recall_total",1.0,"returned"), number=n, repeat=5)
        print("NR_DIAGNOSTICS_BENCH record_median_us=%.3f samples=%d" %
              (statistics.median(timings)*1e6/n,len(STAGES)*SAMPLE_LIMIT))
