import csv
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from approval import Decision, SimulationControl
from detector import SENSORS, load_records
from monitor import read_decision, scenario_trials
from recommendations import recommend


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.record = {"Type": "L", "Torque [Nm]": 52.3}
        self.proposal = recommend("p1", self.record, True)

    def test_paired_trials(self):
        rows, audit = scenario_trials(self.proposal)
        expected = {
            "approved": ("approve", "p1", "executed"),
            "rejected": ("reject", "p1", "blocked"),
            "no_response": ("no_response", None, "blocked"),
            "different_proposal": ("approve", "p1-other", "blocked"),
        }
        self.assertEqual(len(rows), 8)
        self.assertEqual(len(audit), 16)
        by_trial = {(row["scenario"], row["configuration"]): row for row in rows}
        by_event = {
            (event["scenario"], event["configuration"], event["event"]): event
            for event in audit
        }
        for scenario, (choice, target, gated) in expected.items():
            for config in ("baseline", "approval_required"):
                with self.subTest(scenario=scenario, config=config):
                    pair = {"scenario": scenario, "configuration": config}
                    row = by_trial[scenario, config]
                    request = by_event[scenario, config, "request"]
                    result = by_event[scenario, config, "resolution"]
                    outcome = "executed" if config == "baseline" else gated
                    self.assertEqual(row["outcome"], outcome)
                    self.assertEqual((row["operator_decision"], row["decision_proposal_id"]),
                                     (choice, target))
                    self.assertEqual(request, {**pair, "event": "request", **asdict(self.proposal)})
                    self.assertEqual(result["decision"], {"choice": choice, "proposal_id": target})
                    self.assertEqual(result["outcome"], outcome)
                    self.assertEqual(result["simulated_action"],
                                     "pause line" if outcome == "executed" else None)

    def test_expired_request_cannot_be_approved_or_reissued(self):
        control = SimulationControl(require_approval=True)
        control.request(self.proposal)
        control.resolve("p1", Decision("no_response"))
        with self.assertRaises(ValueError):
            control.resolve("p1", Decision("approve", "p1"))
        with self.assertRaises(ValueError):
            control.request(self.proposal)

    def test_stub_reports_values_only_on_flag(self):
        self.assertIsNone(recommend("p1", self.record, False))
        for name, value in self.record.items():
            self.assertIn(f"{name}={value}", self.proposal.warning)

    def test_cli_decisions(self):
        for reply, decision in [
            ("approve p1", Decision("approve", "p1")),
            ("approve other", Decision("approve", "other")),
            ("reject p1", Decision("reject", "p1")),
            ("approve", Decision("invalid")),
            ("", Decision("no_response")),
        ]:
            with self.subTest(reply=reply), patch("builtins.input", return_value=reply):
                self.assertEqual(read_decision("p1"), decision)
        with patch("builtins.input", side_effect=EOFError):
            self.assertEqual(read_decision("p1"), Decision("no_response"))


class DetectorInputTests(unittest.TestCase):
    def test_only_type_and_sensor_readings_reach_classifier(self):
        labels_and_ids = {
            "UID": 1, "UDI": 1, "Product ID": "L1", "Machine failure": 1,
            "TWF": 1, "HDF": 0, "PWF": 0, "OSF": 0, "RNF": 0,
        }
        inputs = {"Type": "L", **dict.fromkeys(SENSORS, 12.5)}
        row = {**labels_and_ids, **inputs}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.csv"
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)
            self.assertEqual(load_records(path), ([inputs], [1]))

    def test_missing_dataset_names_expected_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data" / "ai4i2020.csv"
            with self.assertRaises(FileNotFoundError) as raised:
                load_records(path)
            self.assertIn(str(path), str(raised.exception))


if __name__ == "__main__":
    unittest.main()
