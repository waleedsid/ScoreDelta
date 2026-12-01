from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from scoredelta.cli import main


class CLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def call(self, args):
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            return main(args)

    def demo(self):
        self.assertEqual(self.call(["demo","--directory",str(self.directory)]),0)

    def test_demo_real_csv_and_offline_report(self):
        self.demo()
        r = json.loads((self.directory/"report.json").read_text())
        self.assertEqual(r["scores"]["delta"],-5)
        html = (self.directory/"report.html").read_text(encoding="utf-8")
        self.assertIn("Synthetic demo", html)
        self.assertIn("<svg",html)
        self.assertNotIn("<script",html)
        self.assertNotIn("https://",html)

    def test_no_overwrite_without_explicit_force(self):
        self.demo()
        with self.assertRaises(SystemExit) as error:
            self.call(["demo","--directory",str(self.directory)])
        self.assertEqual(error.exception.code,2)

    def test_output_cannot_clobber_input_even_with_force(self):
        self.demo()
        old,new = self.directory/"old.csv",self.directory/"new.csv"
        original = old.read_bytes()
        with self.assertRaises(SystemExit):
            self.call(["compare",str(old),str(new),"--output",str(old),"--force"])
        self.assertEqual(original,old.read_bytes())

    def test_ci_gate_and_json_output(self):
        self.demo()
        args=["compare",str(self.directory/"old.csv"),str(self.directory/"new.csv"),
              "--output",str(self.directory/"comparison.html"),"--json",str(self.directory/"comparison.json"),"--fail-on-confounding"]
        self.assertEqual(self.call(args),1)
        self.assertTrue((self.directory/"comparison.html").exists())

    def test_ci_gate_allows_prediction_only_change(self):
        path=self.directory/"input.csv"
        path.write_text("case_id,actual,prediction\na,1,2\n")
        new=self.directory/"new.csv"
        new.write_text("case_id,actual,prediction\na,1,1\n")
        self.assertEqual(self.call(["compare",str(path),str(new),"--output",str(self.directory/"r.html"),"--fail-on-confounding"]),0)

    def test_console_output_works_with_windows_encoding(self):
        output=io.BytesIO()
        stream=io.TextIOWrapper(output, encoding="cp1252", write_through=True)
        with redirect_stdout(stream):
            self.assertEqual(main(["demo","--directory",str(self.directory)]),0)
        self.assertIn(b"6 -> 1",output.getvalue())

    def test_two_outputs_cannot_alias(self):
        self.demo()
        destination=str(self.directory/"same")
        with self.assertRaises(SystemExit):
            self.call(["compare",str(self.directory/"old.csv"),str(self.directory/"new.csv"),"--output",destination,"--json",destination])

    def test_hardlink_input_alias_refused(self):
        self.demo()
        import os
        alias=self.directory/"alias.html"
        try:
            os.link(self.directory/"old.csv",alias)
        except OSError:
            self.skipTest("Hard links unavailable")
        with self.assertRaises(SystemExit):
            self.call(["compare",str(self.directory/"old.csv"),str(self.directory/"new.csv"),"--output",str(alias),"--force"])

    def test_error_exit_without_fake_report_on_invalid_input(self):
        bad=self.directory/"bad.csv";bad.write_text("case_id,actual,prediction\na,NaN,0\n")
        output=self.directory/"should-not-exist.html"
        with self.assertRaises(SystemExit) as error:
            self.call(["compare",str(bad),str(bad),"--output",str(output)])
        self.assertEqual(error.exception.code,2)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
