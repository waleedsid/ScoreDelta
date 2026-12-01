import copy
import csv
import io
import json
import math
from pathlib import Path
import random
import tempfile
import unittest

from scoredelta import SnapshotError, compare, read_snapshot
from scoredelta.cli import DEMO_OLD, DEMO_NEW
from scoredelta.report import render


def mapping(rows):
    return {key: (float(y),float(p)) for key,y,p in rows}


class Accounting(unittest.TestCase):
    def test_large_finite_mae_allocation_avoids_intermediate_overflow(self):
        result = compare({'a': (0,1e308)}, {'a': (0,0)})
        self.assertEqual(result['components']['prediction_changes_on_shared'], -1e308)
        self.assertEqual(result['reconciled_delta'], -1e308)

    def test_known_demo_components(self):
        result = compare(mapping(DEMO_OLD), mapping(DEMO_NEW))
        self.assertEqual(result["scores"]["old_full"], 6)
        self.assertEqual(result["scores"]["new_full"], 1)
        terms = result["components"]
        self.assertAlmostEqual(terms["old_population_to_shared"], -2)
        self.assertAlmostEqual(terms["prediction_changes_on_shared"], -2)
        self.assertAlmostEqual(terms["label_changes_on_shared"], -2/3)
        self.assertAlmostEqual(terms["shared_to_new_population"], -1/3)
        self.assertAlmostEqual(sum(terms.values()), -5)

    def test_identical_snapshots_zero_all_terms(self):
        data = mapping(DEMO_OLD)
        for metric in ["mae","mse","rmse"]:
            r = compare(data, data, metric=metric)
            self.assertTrue(all(v == 0 for v in r["components"].values()))

    def test_prediction_only_change(self):
        old = {"a": (0,4), "b": (0,2)}
        new = {"a": (0,2), "b": (0,0)}
        r = compare(old,new)
        self.assertEqual(r["components"]["prediction_changes_on_shared"], -2)
        self.assertEqual(r["components"]["label_changes_on_shared"], 0)
        self.assertEqual(r["components"]["old_population_to_shared"], 0)

    def test_label_only_change(self):
        r = compare({"a":(0,2)}, {"a":(2,2)})
        self.assertEqual(r["components"]["label_changes_on_shared"], -2)
        self.assertEqual(r["components"]["prediction_changes_on_shared"], 0)

    def test_population_only_change(self):
        r = compare({"shared":(0,1),"removed":(0,9)}, {"shared":(0,1),"added":(0,1)})
        self.assertEqual(r["scores"]["delta"], -4)
        self.assertEqual(r["components"]["prediction_changes_on_shared"], 0)
        self.assertEqual(r["components"]["label_changes_on_shared"], 0)

    def test_rmse_and_mse_known(self):
        data = {"a":(0,3),"b":(0,4)}
        self.assertAlmostEqual(compare(data,data,metric="rmse")["scores"]["old_full"], math.sqrt(12.5))
        self.assertEqual(compare(data,data,metric="mse")["scores"]["old_full"], 12.5)

    def test_brier_known_and_binary_guards(self):
        data = {"a":(1,.8),"b":(0,.2)}
        self.assertAlmostEqual(compare(data,data,metric="brier")["scores"]["old_full"], .04)
        for bad in [{"a":(2,.5)},{"a":(0,1.1)},{"a":(.2,.3)}]:
            with self.assertRaises(SnapshotError):
                compare(bad,bad,metric="brier")

    def test_empty_and_disjoint_fail(self):
        for a,b in [({},{}), ({"a":(0,0)},{"b":(0,0)})]:
            with self.assertRaises(SnapshotError):
                compare(a,b)

    def test_nonfinite_and_malformed_fail(self):
        for pair in [(0,float("nan")),(float("inf"),0), (0,), 4, ("x",2)]:
            with self.assertRaises(SnapshotError):
                compare({"a":pair},{"a":(0,0)})

    def test_extreme_rmse_finite_and_mse_overflow_rejected(self):
        data = {"a":(0,1e200),"b":(0,1e200)}
        self.assertAlmostEqual(compare(data,data,metric="rmse")["scores"]["old_full"]/1e200,1)
        with self.assertRaises(SnapshotError):
            compare(data,data,metric="mse")

    def test_randomized_reconciliation_and_swap_symmetry(self):
        rng = random.Random(42)
        for metric in ["mae","mse","rmse","brier"]:
            for _ in range(30):
                old = {str(i):(rng.randint(0,1),rng.random()) for i in range(15)}
                new = {str(i):(rng.randint(0,1),rng.random()) for i in range(5,20)}
                forward, reverse = compare(old,new,metric=metric),compare(new,old,metric=metric)
                self.assertAlmostEqual(sum(forward["components"].values()),forward["scores"]["delta"])
                for name in ["prediction_changes_on_shared","label_changes_on_shared"]:
                    self.assertAlmostEqual(forward["components"][name],-reverse["components"][name])
                self.assertAlmostEqual(forward["components"]["old_population_to_shared"],-reverse["components"]["shared_to_new_population"])

    def test_input_not_mutated(self):
        old,new = mapping(DEMO_OLD),mapping(DEMO_NEW)
        originals = copy.deepcopy((old,new))
        compare(old,new)
        self.assertEqual((old,new),originals)

    def test_default_report_excludes_ids_and_values(self):
        old = {"PRIVATE_CASE_123":(1234567,1234569)}
        result = compare(old,old)
        self.assertNotIn("PRIVATE_CASE_123",json.dumps(result))
        self.assertNotIn("PRIVATE_CASE_123",render(result))
        self.assertNotIn("1234567",render(result))

    def test_requested_evidence_bounded_and_html_escaped(self):
        key = '<script>alert("case")</script>'
        r = compare({key:(0,2)}, {key:(1,3)},include_ids=True,evidence_limit=1)
        html = render(r)
        self.assertNotIn(key,html)
        self.assertIn("&lt;script&gt;",html)
        self.assertNotIn("<script",html)
        none = compare({key:(0,2)},{key:(1,3)},include_ids=True,evidence_limit=0)
        self.assertEqual(none["evidence"]["revised_labels"]["ids"],[])
        self.assertEqual(none["evidence"]["revised_labels"]["total"],1)


class CSVInput(unittest.TestCase):
    def read(self, text, **options):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"snapshot.csv"
            path.write_text(text,encoding="utf-8")
            return read_snapshot(path,**options)

    def test_bom_quoting_custom_columns_and_leading_zero_id(self):
        records = self.read('\ufeffID,y,p\n"001,alpha",2,3\n',id_column="ID",target_column="y",prediction_column="p")
        self.assertEqual(records,{"001,alpha":(2,3)})

    def test_exact_id_semantics_preserve_spaces(self):
        records = self.read("case_id,actual,prediction\n01,2,3\n1,2,3\n 1,2,3\n")
        self.assertEqual(len(records),3)

    def test_bad_headers_and_missing_columns(self):
        for text in ["case_id,actual,actual\na,2,3\n",",actual,prediction\na,2,3\n","case_id,y,p\na,2,3\n",""]:
            with self.assertRaises(SnapshotError):
                self.read(text)

    def test_ragged_and_invalid_records(self):
        for row in ["a,2","a,2,3,4",",2,3","a,NaN,2","a,2,inf","a,,2"]:
            with self.assertRaises(SnapshotError):
                self.read("case_id,actual,prediction\n"+row+"\n")

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(SnapshotError):
            self.read("case_id,actual,prediction\na,1,2\na,1,2\n")

    def test_header_only_and_row_limit(self):
        with self.assertRaises(SnapshotError):
            self.read("case_id,actual,prediction\n")
        with self.assertRaises(SnapshotError):
            self.read("case_id,actual,prediction\na,1,2\nb,1,2\n",max_rows=1)


if __name__ == "__main__":
    unittest.main()
