import unittest

from tests.helpers import base, ids, review, row


def add(data, *rows):
    data["entries.csv"] += list(rows)
    return data


class CorrectionTests(unittest.TestCase):
    def test_chain_of_three_gives_last_value(self):
        # R1 26.4 (out) -> R6 30.0 (out) -> R7 22.5 (in): the effective value is in limits.
        data = base()
        data["entries.csv"][0]["value"] = "26.4"
        add(data, row("R6", "S010", "E011", "30.0", "degC", "06:15", corr="R1", note="misread"),
            row("R7", "S010", "E011", "22.5", "degC", "06:16", corr="R6", note="misread again"))
        self.assertEqual(ids(review(data)), ["BRR031"])
        # Reverse: last value out of limits gives BRR002 on R7.
        data["entries.csv"][-1]["value"] = "26.0"
        found = [f for f in review(data) if f.id == "BRR002"]
        self.assertEqual([f.row_id for f in found], ["R7"])

    def test_brr030_correction_without_note(self):
        data = add(base(), row("R6", "S010", "E011", "22.1", "degC", "06:15", corr="R1"))
        self.assertEqual(sorted(ids(review(data))), ["BRR030", "BRR031"])

    def test_brr031_count_per_step(self):
        data = add(base(),
                   row("R6", "S010", "E011", "22.1", "degC", "06:15", corr="R1", note="fix"),
                   row("R7", "S010", "E013", "b", "", "06:16", corr="R3", note="fix"))
        found = review(data)
        self.assertEqual([(f.id, f.step_id, f.message) for f in found],
                         [("BRR031", "S010", "2 correction(s) in step")])

    def test_brr032_unknown_row(self):
        data = add(base(), row("R6", "S010", "E011", "22.1", "degC", "06:15", corr="R99", note="fix"))
        found = review(data)
        self.assertEqual(sorted(ids(found)), ["BRR031", "BRR032"])
        self.assertIn("unknown row", [f for f in found if f.id == "BRR032"][0].message)

    def test_brr032_other_entry(self):
        data = add(base(), row("R6", "S010", "E011", "22.1", "degC", "06:15", corr="R2", note="fix"))
        found = [f for f in review(data) if f.id == "BRR032"]
        self.assertEqual(len(found), 1)
        self.assertIn("another batch, step, or entry", found[0].message)

    def test_brr032_loop(self):
        data = add(base(),
                   row("R6", "S010", "E014", "x", "", "06:15", corr="R7", note="fix"),
                   row("R7", "S010", "E014", "y", "", "06:16", corr="R6", note="fix"))
        found = [f for f in review(data) if f.id == "BRR032"]
        self.assertEqual([f.row_id for f in found], ["R6", "R7"])
        self.assertIn("loop", found[0].message)


if __name__ == "__main__":
    unittest.main()
