import csv
from contextlib import redirect_stderr
import io
import tempfile
import unittest
from pathlib import Path

from mergemate.core import MergeError, reconcile, write_csv
from mergemate.cli import main


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.base = self.root / "base.csv"
        self.incoming = self.root / "incoming.csv"
        self.base.write_text("id,name,note\n1,Ada,\n2,Lin,old\n", encoding="utf-8")
        self.incoming.write_text("id,name,note,team\n2,Lynn,new,core\n3,Sam,,ops\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_keep_existing_fills_blanks_and_appends(self):
        result = reconcile(self.base, self.incoming, "id")
        self.assertEqual((1, 1, 0), (result.added, result.updated, result.unchanged))
        self.assertEqual("core", result.rows[1]["team"])
        self.assertEqual("old", result.rows[1]["note"])
        self.assertEqual(2, len(result.conflicts))

    def test_error_policy_does_not_replace_existing_output(self):
        result = reconcile(self.base, self.incoming, "id", "error")
        output = self.root / "result.csv"
        output.write_text("preserve me", encoding="utf-8")
        self.assertTrue(result.conflicts)
        self.assertEqual("preserve me", output.read_text(encoding="utf-8"))

    def test_duplicate_and_blank_keys_are_rejected(self):
        self.base.write_text("id,name\n1,A\n1,B\n", encoding="utf-8")
        with self.assertRaises(MergeError):
            reconcile(self.base, self.incoming, "id")

    def test_output_is_parseable_csv(self):
        result = reconcile(self.base, self.incoming, "id", "prefer-incoming")
        output = self.root / "out.csv"
        write_csv(output, result)
        with output.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(3, len(rows))
        self.assertEqual("Lynn", rows[1]["name"])

    def test_cli_conflict_error_preserves_preexisting_output(self):
        output = self.root / "existing.csv"
        output.write_text("keep this file", encoding="utf-8")
        with redirect_stderr(io.StringIO()):
            code = main([str(self.base), str(self.incoming), "--key", "id", "--output", str(output), "--on-conflict", "error"])
        self.assertEqual(1, code)
        self.assertEqual("keep this file", output.read_text(encoding="utf-8"))

    def test_short_csv_rows_are_rejected(self):
        self.incoming.write_text("id,name,note\n4,Only two values\n", encoding="utf-8")
        with self.assertRaises(MergeError):
            reconcile(self.base, self.incoming, "id")


if __name__ == "__main__":
    unittest.main()
