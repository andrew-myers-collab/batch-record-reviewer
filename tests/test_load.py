import contextlib
import io
import os
import tempfile
import unittest

from brr import cli


def main(argv):
    with contextlib.redirect_stderr(io.StringIO()):
        return cli.main(argv)
from brr.load import load_export, load_template
from brr.model import InputError
from tests.helpers import base, ids, review, row, template_copy, write


class LoadTests(unittest.TestCase):
    def test_baseline_has_no_exception(self):
        self.assertEqual(ids(review(base())), [])

    def test_missing_column_exits_2(self):
        data = base()
        for r in data["entries.csv"]:
            del r["note"]
        with tempfile.TemporaryDirectory() as tmp:
            tpath, epath = write(tmp, data)
            self.assertEqual(main(["review", "--template", tpath, "--data", epath]), 2)

    def test_duplicate_row_id(self):
        data = base()
        data["entries.csv"].append(row("R1", "S010", "E014", "x", "", "06:15"))
        with tempfile.TemporaryDirectory() as tmp:
            _, epath = write(tmp, data)
            with self.assertRaisesRegex(InputError, "duplicate row_id R1"):
                load_export(epath)

    def test_bad_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.json")
            with open(path, "w") as f:
                f.write("{not json")
            with self.assertRaisesRegex(InputError, "bad JSON"):
                load_template(path)

    def test_template_duplicate_step_ids(self):
        t = template_copy()
        t["steps"][2]["step_id"] = "S020"
        with tempfile.TemporaryDirectory() as tmp:
            tpath, _ = write(tmp, base(), t)
            with self.assertRaisesRegex(InputError, "S020 is not unique"):
                load_template(tpath)

    def test_extra_columns_ignored(self):
        data = base()
        for r in data["entries.csv"]:
            r["extra_col"] = "ignored"
        self.assertEqual(ids(review(data)), [])

    def test_empty_export_folder_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            tpath, _ = write(tmp, {})
            empty = os.path.join(tmp, "empty")
            os.makedirs(empty)
            self.assertEqual(main(["review", "--template", tpath, "--data", empty]), 2)


if __name__ == "__main__":
    unittest.main()
