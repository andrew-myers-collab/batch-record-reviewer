import unittest

from tests.helpers import base, ids, review, row, ts


class OrderTests(unittest.TestCase):
    def test_brr010_step_starts_before_previous_ends(self):
        data = base()
        data["entries.csv"][3]["recorded_at"] = ts("06:13")  # S020 before S010 last entry 06:14
        data["signatures.csv"][2]["signed_at"] = ts("07:10")
        found = review(data)
        self.assertEqual([(f.id, f.step_id) for f in found], [("BRR010", "S020")])

    def test_parallel_steps_equal_seq_give_none(self):
        data = base()
        # S021 (seq 20) starts before S020 (seq 20) ends: parallel steps, no BRR010.
        data["entries.csv"][3]["recorded_at"] = ts("07:06")
        data["entries.csv"][4]["recorded_at"] = ts("07:01")
        self.assertEqual(ids(review(data)), [])

    def test_brr011_before_start(self):
        data = base()
        data["entries.csv"][0]["recorded_at"] = ts("05:50")
        self.assertEqual(ids(review(data)), ["BRR011"])

    def test_brr011_after_close(self):
        data = base()
        data["signatures.csv"][5]["signed_at"] = ts("12:30")
        found = review(data)
        self.assertEqual([(f.id, f.step_id) for f in found], [("BRR011", "S021")])

    def test_brr012_step_too_long(self):
        data = base()
        data["entries.csv"].append(row("R6", "S020", "E021", "5.0", "kg", "07:31", corr="R4",
                                       note="late fix"))  # corrections do not count
        data["entries.csv"][2]["recorded_at"] = ts("06:41")  # 31 min after 06:10
        data["signatures.csv"][0]["signed_at"] = ts("06:45")
        data["signatures.csv"][1]["signed_at"] = ts("06:50")
        data["signatures.csv"][3]["signed_at"] = ts("07:40")
        found = review(data)
        self.assertEqual(sorted((f.id, f.step_id) for f in found),
                         [("BRR012", "S010"), ("BRR031", "S020")])


if __name__ == "__main__":
    unittest.main()
