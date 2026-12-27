"""Aggregate only. Feed labelled outcomes in memory; never audio or transcripts."""

from math import ceil


class Benchmark:
    def __init__(self):
        self.counts = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
        self.delays = []

    def observe(self, expected, detected, elapsed_ms):
        self.counts[
            ("t" if expected == detected else "f") + ("p" if detected else "n")
        ] += 1
        if expected and detected:
            self.delays.append(elapsed_ms)

    def report(self):
        def ratio(a, b):
            return a / (a + b) if a + b else None

        tp, fp, tn, fn = (self.counts[k] for k in ("tp", "fp", "tn", "fn"))
        return {
            **self.counts,
            "recall": ratio(tp, fn),
            "precision": ratio(tp, fp),
            "fpr": ratio(fp, tn),
            "p95_ms": sorted(self.delays)[ceil(0.95 * len(self.delays)) - 1]
            if self.delays
            else None,
        }
