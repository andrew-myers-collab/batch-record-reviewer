import unittest

from tests.helpers import base, ids, review, row


def with_value(index, value, unit=None):
    data = base()
    data["entries.csv"][index]["value"] = value
    if unit is not None:
        data["entries.csv"][index]["unit"] = unit
    return review(data)


class EntryTests(unittest.TestCase):
    def test_brr001_missing_row_and_empty_value(self):
        data = base()
        del data["entries.csv"][2]  # E013
        found = review(data)
        self.assertEqual([(f.id, f.entry_id) for f in found], [("BRR001", "E013")])
        self.assertEqual(ids(with_value(0, "")), ["BRR001"])

    def test_brr002_outside_limits(self):
        found = with_value(0, "26.4")
        self.assertEqual(ids(found), ["BRR002"])
        self.assertEqual(found[0].message, "value 26.4 degC outside 20.0..25.0")

    def test_brr002_not_a_number(self):
        self.assertEqual(ids(with_value(0, "warm")), ["BRR002"])
        self.assertEqual(ids(with_value(0, "nan")), ["BRR002"])

    def test_brr003_alert_limits(self):
        self.assertEqual(ids(with_value(0, "24.5")), ["BRR003"])
        self.assertEqual(ids(with_value(0, "20.5")), ["BRR003"])

    def test_brr004_unit_differs(self):
        self.assertEqual(ids(with_value(0, "22.0", "C")), ["BRR004"])
        self.assertEqual(ids(with_value(0, "22.0", " degC ")), [])  # trim only

    def test_brr005_choice_not_in_options(self):
        self.assertEqual(ids(with_value(2, "maybe")), ["BRR005"])

    def test_brr005_check_not_yes_or_no(self):
        self.assertEqual(ids(with_value(1, "Y")), ["BRR005"])

    def test_brr006_required_check_no(self):
        self.assertEqual(ids(with_value(1, "no")), ["BRR006"])

    def test_brr007_unknown_step_and_entry(self):
        data = base()
        data["entries.csv"] += [row("R8", "S010", "E099", "1", "", "06:15"),
                                row("R9", "S099", "E991", "1", "", "06:16")]
        found = review(data)
        self.assertEqual([(f.id, f.row_id) for f in found if f.id == "BRR007"],
                         [("BRR007", "R8"), ("BRR007", "R9")])

    def test_inclusive_limits_give_no_exception(self):
        # low/high equal the alert limits here, so the edge values must give nothing.
        from tests.helpers import template_copy
        t = template_copy()
        e = t["steps"][0]["entries"][0]
        e["alert_low"], e["alert_high"] = 20.0, 25.0
        for v in ("20.0", "25.0", "20", "25"):
            data = base()
            data["entries.csv"][0]["value"] = v
            self.assertEqual(ids(review(data, t)), [], v)


if __name__ == "__main__":
    unittest.main()
