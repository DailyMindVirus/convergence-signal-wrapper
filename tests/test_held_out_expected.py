import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE / "held-out-expected.jsonl"

REQUIRED = [
    "as_of",
    "phase_scores",
    "arc_adj",
    "band",
    "gate_met",
    "skeptic_disagreement",
    "templates",
]


class HeldOutExpectedLog(unittest.TestCase):
    def test_held_out_log_shape(self):
        rows = [json.loads(line) for line in LOG.read_text().splitlines() if line.strip()]
        self.assertEqual([r["as_of"] for r in rows], [
            "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11",
            "2026-12-12", "2026-12-13", "2026-12-14", "2026-12-15",
        ])
        for row in rows:
            for key in REQUIRED:
                self.assertIn(key, row)
            self.assertEqual(set(row["phase_scores"]), {"P1", "P2", "P3", "P4", "P5", "P6"})
            self.assertIn("D", row["skeptic_disagreement"])
            self.assertEqual(set(row["templates"]), {"pandemic-tabletop", "ai-misuse-warning"})


if __name__ == "__main__":
    unittest.main()
