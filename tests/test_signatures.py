import unittest

from tests.helpers import base, ids, review, row, template_copy, ts


def drop_sig(data, step, meaning):
    data["signatures.csv"] = [s for s in data["signatures.csv"]
                              if not (s["step_id"] == step and s["meaning"] == meaning)]
    return data


class SignatureTests(unittest.TestCase):
    def test_brr020_no_performed(self):
        found = review(drop_sig(base(), "S020", "performed"))
        self.assertEqual([(f.id, f.step_id) for f in found], [("BRR020", "S020")])

    def test_brr021_no_verified(self):
        found = review(drop_sig(base(), "S010", "verified"))
        self.assertEqual([(f.id, f.step_id) for f in found], [("BRR021", "S010")])

    def test_empty_verified_list_needs_none(self):
        t = template_copy()
        t["steps"][1]["signatures"]["verified"] = []
        self.assertEqual(ids(review(drop_sig(base(), "S020", "verified"), t)), [])

    def test_brr022_same_user_both(self):
        t = template_copy()
        t["steps"][0]["signatures"]["performed"] = ["operator", "supervisor"]
        data = base()
        data["signatures.csv"][0]["user_id"] = "U2"
        found = review(data, t)
        self.assertEqual([(f.id, f.step_id) for f in found], [("BRR022", "S010")])

    def test_brr023_signed_before_last_entry(self):
        data = base()
        data["signatures.csv"][0]["signed_at"] = ts("06:13")  # last S010 entry is 06:14
        found = review(data)
        self.assertEqual([(f.id, f.step_id) for f in found], [("BRR023", "S010")])

    def test_brr024_correction_after_verified(self):
        data = base()
        data["entries.csv"].append(row("R6", "S020", "E021", "5.1", "kg", "07:20", corr="R4",
                                       note="typo"))
        found = review(data)
        self.assertEqual(sorted((f.id, f.row_id) for f in found),
                         [("BRR024", "R6"), ("BRR031", "")])
        # The correction itself does not move BRR023: the signature still follows the last original.
        self.assertNotIn("BRR023", ids(found))

    def test_brr025_role(self):
        data = base()
        data["users.csv"].append({"user_id": "U5", "display_name": "Demo Operator 5",
                                  "roles": "operator", "active_from": "", "active_to": ""})
        data["signatures.csv"][1]["user_id"] = "U5"  # operator signs verified
        found = review(data)
        self.assertEqual(ids(found), ["BRR025"])
        self.assertIn("no template role", found[0].message)

    def test_brr025_inactive_and_unknown(self):
        data = base()
        data["signatures.csv"][1]["user_id"] = "U3"  # active to 2026-10-31
        data["signatures.csv"][3]["user_id"] = "U-NOBODY"
        found = review(data)
        self.assertEqual([(f.id, f.step_id) for f in found], [("BRR025", "S010"), ("BRR025", "S020")])
        self.assertIn("not active", found[0].message)
        self.assertIn("not in users.csv", found[1].message)

    def test_brr026_entry_user_unknown_or_inactive(self):
        data = base()
        data["entries.csv"][0]["user_id"] = "U-OP-09"
        data["users.csv"].append({"user_id": "U4", "display_name": "Demo Operator 4",
                                  "roles": "operator", "active_from": "2026-12-01", "active_to": ""})
        data["entries.csv"][3]["user_id"] = "U4"  # not active yet on 2026-11-02
        found = review(data)
        self.assertEqual([(f.id, f.row_id) for f in found], [("BRR026", "R1"), ("BRR026", "R4")])


if __name__ == "__main__":
    unittest.main()
