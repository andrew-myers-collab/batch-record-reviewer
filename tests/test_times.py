import unittest
from datetime import datetime, timezone

from brr import times
from tests.helpers import base, ids, review


class TimesTests(unittest.TestCase):
    def test_offset_kept_and_compared_in_utc(self):
        t, _ = times.parse("2026-11-02T06:10:00-06:00")
        self.assertEqual(t, datetime(2026, 11, 2, 12, 10, tzinfo=timezone.utc))
        # 07:05-06:00 is 13:05 UTC: inside a 06:00..14:00 UTC window, so no BRR011.
        data = base()
        data["entries.csv"][4]["recorded_at"] = "2026-11-02T01:05:00-06:00"
        self.assertNotIn("BRR011", ids(review(data)))
        data["entries.csv"][4]["recorded_at"] = "2026-11-02T07:05:00-06:00"
        self.assertIn("BRR011", ids(review(data)))  # 13:05 UTC is after close 12:00 UTC

    def test_no_offset_gives_brr013_and_no_time_check(self):
        self.assertEqual(times.parse("2026-11-02T06:10:00"), (None, "has no UTC offset"))
        self.assertEqual(times.parse("02/11/2026 06:10")[1], "is not ISO 8601")
        data = base()
        data["entries.csv"][0]["recorded_at"] = "2026-11-02T23:59:00"  # would be after close
        found = review(data)
        self.assertEqual(ids(found), ["BRR013"])
        self.assertEqual(found[0].row_id, "R1")

    def test_z_suffix_accepted(self):
        self.assertEqual(times.parse("2026-11-02T06:10:00Z")[0],
                         datetime(2026, 11, 2, 6, 10, tzinfo=timezone.utc))
        data = base()
        data["entries.csv"][0]["recorded_at"] = "2026-11-02T06:10:00Z"
        self.assertEqual(ids(review(data)), [])

    def test_dst_offset_change_inside_batch(self):
        # US DST ends 2026-11-01 02:00 local: -05:00 before, -06:00 after.
        data = base()
        data["batches.csv"][0].update(started_at="2026-11-01T01:00:00-05:00",
                                      closed_at="2026-11-01T06:00:00-06:00")
        times_local = ["2026-11-01T01:10:00-05:00", "2026-11-01T01:12:00-05:00",
                       "2026-11-01T01:14:00-05:00",  # S010 before the change
                       "2026-11-01T01:20:00-06:00", "2026-11-01T01:25:00-06:00"]  # S020 after
        for r, t in zip(data["entries.csv"], times_local):
            r["recorded_at"] = t
        for s, t in zip(data["signatures.csv"],
                        ["2026-11-01T01:16:00-05:00", "2026-11-01T01:18:00-05:00"] +
                        ["2026-11-01T01:30:00-06:00", "2026-11-01T01:35:00-06:00"] * 2):
            s["signed_at"] = t
        # Local clock reads 01:20 after 01:14, but S020 is 66 minutes later in UTC: no BRR010.
        self.assertEqual(ids(review(data)), [])
        # 00:05-06:00 is 06:05 UTC, before the last S010 entry at 06:14 UTC.
        data["entries.csv"][3]["recorded_at"] = "2026-11-01T00:05:00-06:00"
        self.assertIn("BRR010", ids(review(data)))


if __name__ == "__main__":
    unittest.main()
