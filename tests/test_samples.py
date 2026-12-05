import importlib.util
import os
import tempfile
import unittest

from brr import report
from brr.load import load_export, load_template

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
FILES = ["template.json", "export/batches.csv", "export/entries.csv",
         "export/signatures.csv", "export/users.csv"]

# The planted exceptions per batch: (check ID, step, entry).
# BRR031 in DEMO-B003 follows from the planted corrections (BRR024, BRR032).
EXPECTED = {
    "DEMO-B001": [],
    "DEMO-B002": [
        ("BRR022", "S020", ""), ("BRR003", "S020", "E023"),
        ("BRR021", "S030", ""), ("BRR002", "S030", "E031"), ("BRR005", "S030", "E033"),
        ("BRR004", "S030", "E034"),
        ("BRR031", "S041", ""), ("BRR030", "S041", "E042"),
        ("BRR050", "S050", "E051"), ("BRR001", "S050", "E052"),
    ],
    "DEMO-B003": [
        ("BRR040", "", ""),
        ("BRR023", "S010", ""),
        ("BRR031", "S020", ""), ("BRR032", "S020", "E021"),
        ("BRR010", "S030", ""), ("BRR012", "S030", ""), ("BRR025", "S030", ""),
        ("BRR013", "S040", "E041"),
        ("BRR026", "S041", "E042"),
        ("BRR031", "S050", ""), ("BRR011", "S050", "E052"), ("BRR024", "S050", "E052"),
    ],
}


def load_generator():
    spec = importlib.util.spec_from_file_location("gen_samples", os.path.join(ROOT, "tools", "gen_samples.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(path):
    with open(path, encoding="utf-8") as f:  # text mode: CRLF and LF compare equal
        return f.read()


class SampleTests(unittest.TestCase):
    def test_generator_deterministic(self):
        gen = load_generator()
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            gen.generate(a)
            gen.generate(b)
            for name in FILES:
                self.assertEqual(read(os.path.join(a, name)), read(os.path.join(b, name)), name)
                self.assertEqual(read(os.path.join(a, name)), read(os.path.join(SAMPLES, name)),
                                 f"samples/{name} is out of date; run tools/gen_samples.py")

    def test_demo_exceptions(self):
        t = load_template(os.path.join(SAMPLES, "template.json"))
        e = load_export(os.path.join(SAMPLES, "export"))
        got = {b.batch_id: [(f.id, f.step_id, f.entry_id) for f in report.review_batch(t, e, b)]
               for b in e.batches}
        self.assertEqual(got, EXPECTED)


if __name__ == "__main__":
    unittest.main()
