from copy import deepcopy
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from datajud_insights.core import analyze, load_fixture, parsed_date, InputError, MAX_BYTES
from datajud_insights.cli import export, DEFAULT_FIXTURE, FILES


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.data, self.digest = load_fixture(DEFAULT_FIXTURE)

    def test_fixture_quality_reconciliation(self):
        report = analyze(self.data, self.digest)
        q = report["quality"]
        self.assertEqual(q["received_hits"], 9)
        self.assertEqual(q["accepted_unique_records"], 5)
        self.assertEqual(q["duplicate_hits"], 1)
        self.assertEqual(q["invalid_hits"], 1)
        self.assertEqual(q["conflicting_record_ids"], 1)
        self.assertEqual(q["conflicting_hits_excluded"], 2)
        self.assertEqual(q["received_hits"], sum(q[k] for k in (
            "accepted_unique_records","duplicate_hits","invalid_hits","conflicting_hits_excluded"
        )))

    def test_groups_and_unknowns(self):
        report = analyze(self.data, self.digest)
        self.assertEqual({r["tribunal"]:r["count"] for r in report["by_tribunal"]}, {"TJMG":2,"TRF1":1,"TRT3":1,"unknown":1})
        self.assertEqual(sum(r["count"] for r in report["by_tribunal_class_year"]), 5)
        self.assertEqual(report["quality"]["unknown_class"], 1)
        self.assertEqual(report["quality"]["unknown_filing_year"], 1)

    def test_monthly_movements(self):
        report = analyze(self.data, self.digest)
        self.assertEqual({r["month"]:r["count"] for r in report["monthly_movements"]},
                         {"2024-01":1,"2024-02":2,"2024-03":1,"2025-03":1,"2025-04":1,"unknown":1})
        self.assertEqual(report["quality"]["accepted_movements"], 7)
        self.assertEqual(report["quality"]["duplicate_movement_items"], 1)
        self.assertEqual(report["quality"]["unknown_movement_month"], 1)
        self.assertEqual(report["quality"]["records_without_valid_movement_list"], 1)

    def test_datetime_policy(self):
        self.assertEqual(str(parsed_date("2024-02-29T23:30:00-03:00")), "2024-03-01")
        self.assertEqual(str(parsed_date("2024-02-29")), "2024-02-29")
        self.assertIsNone(parsed_date("2025-02-29"))
        self.assertIsNone(parsed_date("2024-03-01T02:00:00"))
        self.assertIsNone(parsed_date(2024))

    def test_invalid_timezone_components_are_unknown(self):
        for stamp in ("2024-01-01T00:00:00+00:99", "2024-01-01T00:00:00-0365",
                      "2024-01-01T00:00:00+01:00:60"):
            with self.subTest(stamp=stamp):
                self.assertIsNone(parsed_date(stamp))

    def test_missing_marker_or_envelope(self):
        for data in ({}, {"synthetic_fixture": True}, {"synthetic_fixture": False,"hits":{"hits":[]}}):
            with self.subTest(data=data), self.assertRaises(InputError):
                analyze(data, self.digest)

    def test_reject_unexpected_sensitive_fields(self):
        data = deepcopy(self.data)
        data["hits"]["hits"][1]["_source"]["partes"] = ["synthetic disallowed field"]
        result = analyze(data, self.digest)
        self.assertEqual(result["quality"]["invalid_hits"], 2)
        self.assertNotIn("partes", json.dumps(result))

    def test_reject_non_synthetic_case_format(self):
        data = deepcopy(self.data)
        data["hits"]["hits"][1]["_source"]["numeroProcesso"] = "NOT-A-DEMO-CASE"
        self.assertEqual(analyze(data, self.digest)["quality"]["invalid_hits"], 2)

    def test_reject_nonpublic_marker(self):
        data = deepcopy(self.data)
        data["hits"]["hits"][1]["_source"]["nivelSigilo"] = 1
        self.assertEqual(analyze(data, self.digest)["quality"]["invalid_hits"], 2)

    def test_conflicts_order_independent(self):
        report = analyze(self.data, self.digest)
        data = deepcopy(self.data)
        data["hits"]["hits"].reverse()
        self.assertEqual(report, analyze(data, self.digest))

    def test_empty_and_partial_inputs(self):
        data = {"synthetic_fixture":True, "timed_out":True,
                "hits":{"total":{"value":200,"relation":"gte"},"hits":[]}}
        report = analyze(data, self.digest)
        self.assertEqual(report["by_tribunal"], [])
        self.assertEqual(report["reported_total"], {"value":200,"relation":"gte"})
        self.assertTrue(report["response_timed_out"])
        self.assertIn("received hits only",report["scope"])

    def test_report_no_identifiers(self):
        result = json.dumps(analyze(self.data,self.digest))
        self.assertNotIn("SYNTHETIC-RECORD-", result)
        self.assertNotIn("SYNTHETIC-CASE-", result)
        self.assertIn("not a deadline", result)


class ExportTests(unittest.TestCase):
    def test_byte_reproducibility_and_csv(self):
        data,digest = load_fixture(DEFAULT_FIXTURE)
        report = analyze(data,digest)
        with tempfile.TemporaryDirectory() as temp:
            a,b = Path(temp)/"a",Path(temp)/"b"
            export(report,a)
            export(report,b)
            for name in FILES:
                self.assertEqual((a/name).read_bytes(), (b/name).read_bytes())
            with (a/"cases_by_group.csv").open(encoding="utf-8") as f:
                self.assertEqual(sum(int(row["count"]) for row in csv.DictReader(f)),5)
            self.assertIn("Synthetic judicial metadata overview",(a/"dashboard.html").read_text())

    def test_refuse_overwrite_without_force(self):
        data,digest = load_fixture(DEFAULT_FIXTURE)
        report = analyze(data,digest)
        with tempfile.TemporaryDirectory() as temp:
            export(report,temp)
            with self.assertRaises(InputError):
                export(report,temp)
            export(report,temp,force=True)

    def test_bounded_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"fixture.json"
            for body in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{invalid', b' '* (MAX_BYTES+1)):
                path.write_bytes(body)
                with self.subTest(size=len(body)), self.assertRaises(InputError):
                    load_fixture(path)

    def test_json_numeric_overflow_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.json"
            path.write_text('{"number": 1e999}')
            with self.assertRaises(InputError):
                load_fixture(path)
            path.write_text('{"number": ' + '9' * 5000 + '}')
            with self.assertRaises(InputError):
                load_fixture(path)

    def test_cli_subprocess(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)/"result"
            result = subprocess.run([sys.executable,"-m","datajud_insights","--output",str(output)],
                                    capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(set(p.name for p in output.iterdir()),set(FILES))
            self.assertEqual(json.loads((output/"report.json").read_text())["quality"]["accepted_unique_records"],5)


if __name__ == "__main__":
    unittest.main()
