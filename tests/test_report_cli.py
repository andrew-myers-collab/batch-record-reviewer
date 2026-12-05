import contextlib
import io
import json
import os
import re
import tempfile
import unittest

from brr.cli import main
from brr.model import CHECK_IDS, FIXED_LINE
from tests.helpers import base, write

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(ROOT, "samples", "template.json")
DATA = os.path.join(ROOT, "samples", "export")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def review(*extra):
    return run("review", "--template", TEMPLATE, "--data", DATA, *extra)


class ReportCliTests(unittest.TestCase):
    def test_exit_codes_0_1_2(self):
        self.assertEqual(review("--batch", "DEMO-B001")[0], 0)
        self.assertEqual(review()[0], 1)
        code, _, err = review("--batch", "DEMO-B999")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("BRR090 error"))
        self.assertEqual(run("summary", "--template", TEMPLATE, "--data", DATA)[0], 1)
        self.assertEqual(run("checks")[0], 0)

    def test_checks_run_lists_all_ids(self):
        data = json.loads(review("--format", "json")[1])
        self.assertEqual(len(data), 3)
        for b in data:
            self.assertEqual(b["checks_run"], CHECK_IDS)
        self.assertEqual(len(CHECK_IDS), 24)

    def test_fixed_line_in_every_format_and_section(self):
        for fmt in ("text", "json", "csv", "md"):
            out = review("--format", fmt)[1]
            self.assertEqual(out.count(FIXED_LINE), 3, fmt)
        md = review("--format", "md")[1]
        self.assertIn(f"**{FIXED_LINE}**", md)
        self.assertEqual(run("summary", "--template", TEMPLATE, "--data", DATA)[1].count(FIXED_LINE), 1)

    def test_no_decision_words(self):
        words = re.compile(r"\b(pass|passed|release|released|approved|compliant)\b", re.I)
        outs = [review("--format", f)[1] for f in ("text", "json", "csv", "md")]
        outs += [run("summary", "--template", TEMPLATE, "--data", DATA, "--format", f)[1]
                 for f in ("text", "json")]
        outs.append(run("checks")[1])
        for out in outs:
            self.assertIsNone(words.search(out.replace(FIXED_LINE, "")))

    def test_json_sorted_keys(self):
        out = review("--format", "json", "--batch", "DEMO-B002")[1]
        data = json.loads(out)
        self.assertEqual(out, json.dumps(data, indent=2, sort_keys=True) + "\n")
        self.assertEqual(list(data[0]), sorted(data[0]))

    def test_batch_filter_and_min_severity(self):
        code, out, _ = review("--batch", "DEMO-B002")
        self.assertEqual(code, 1)
        self.assertIn("DEMO-B002", out)
        self.assertNotIn("DEMO-B003", out)
        self.assertIn("batches: 1, with exceptions: 1", out)
        out = review("--batch", "DEMO-B002", "--min-severity", "error")[1]
        self.assertNotIn(" info ", out)
        self.assertNotIn("warning  DEMO", out)
        self.assertIn("exceptions: 7 error, 0 warning, 0 info", out)

    def test_text_line_format_and_out_file(self):
        out = review("--batch", "DEMO-B002")[1]
        self.assertIn("BRR002 error    DEMO-B002  S030/E031  value 26.4 degC outside 20.0..25.0\n", out)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.csv")
            self.assertEqual(review("--format", "csv", "--out", path)[1], "")
            with open(path, encoding="utf-8") as f:
                self.assertTrue(f.readline().startswith("batch_id,id,severity"))

    def test_summary_counts(self):
        code, out, _ = run("summary", "--template", TEMPLATE, "--data", DATA, "--format", "json")
        rows = {r["batch_id"]: r for r in json.loads(out)}
        self.assertEqual((rows["DEMO-B001"]["error"], rows["DEMO-B001"]["warning"]), (0, 0))
        self.assertEqual(rows["DEMO-B002"]["corrections"], 1)
        self.assertEqual((rows["DEMO-B003"]["error"], rows["DEMO-B003"]["warning"],
                          rows["DEMO-B003"]["info"]), (8, 2, 2))

    def test_template_mismatch_brr040(self):
        data = base()
        data["batches.csv"][0]["template_rev"] = "2"
        with tempfile.TemporaryDirectory() as tmp:
            tpath, epath = write(tmp, data)
            code, out, _ = run("review", "--template", tpath, "--data", epath)
        self.assertEqual(code, 1)
        self.assertIn("BRR040 error    B1  -  batch uses template T-DEMO rev 2", out)


if __name__ == "__main__":
    unittest.main()
