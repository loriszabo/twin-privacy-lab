# SPDX-License-Identifier: MIT

import unittest
from copy import deepcopy
from fractions import Fraction

from twin_privacy.benchmark import overlap_metrics, run_benchmark
from twin_privacy.model import (
    CAP, PRIOR, allowed, channel_metrics, diagnosis_probability, partition, train_demo,
    report_value, total, vulnerability, worlds,
)
from twin_privacy.session import Session


class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.rows = worlds()

    def test_population_matches_balanced_prior(self):
        self.assertEqual(len(self.rows), 16)
        self.assertEqual(total(self.rows), 1)
        self.assertEqual(diagnosis_probability(self.rows), Fraction(1, 2))
        for world in self.rows:
            self.assertEqual(world.profile.oxygen_feature, world.profile.variable_oxygen)
            self.assertEqual(world.profile.vote, int(world.profile.oxygen_feature == world.profile.diagnosis))

    def test_separately_safe_outputs_can_exceed_limit_in_composition(self):
        metrics = overlap_metrics(self.rows)
        self.assertEqual(metrics["model"]["expected"], Fraction(1, 2))
        self.assertEqual(metrics["report"]["expected"], Fraction(11, 20))
        self.assertEqual(metrics["joint"]["expected"], Fraction(13, 20))
        self.assertEqual(metrics["joint"]["worst"], Fraction(143, 206))
        for key in ("model", "report"):
            self.assertLess(metrics[key]["worst"], CAP * max(PRIOR))
        self.assertGreater(metrics["joint"]["worst"], CAP * max(PRIOR))

    def test_personal_model_output_reads_private_inputs(self):
        session = Session()
        score = session.preview("model-score")
        description = session.preview("model-text")
        self.assertFalse(score["allowed"])
        self.assertTrue(description["allowed"])
        self.assertEqual(description["worst_gain"], session.state()["current_gain"])
        self.assertEqual(score["worst_gain"], session.preview("recent-exact")["worst_gain"])

    def test_gate_checks_every_possible_answer_and_depends_on_public_history(self):
        for model, rows in partition(self.rows, lambda row: row.model).items():
            expected, worst = channel_metrics(rows, lambda row: report_value(row, "recent-exact"))
            self.assertLessEqual(expected, worst)
            self.assertEqual(allowed(rows, "recent-exact"), not model)
            self.assertTrue(allowed(rows, "recent-rounded"))
            self.assertEqual(vulnerability(rows), Fraction(1, 2))

    def test_adaptive_benchmark_holds_on_all_checked_prefixes(self):
        result = run_benchmark()
        self.assertGreater(result["adaptive"]["nodes_checked"], 0)
        self.assertEqual(result["fixed"]["expected_distinct_answers"], 3)
        self.assertEqual(result["adaptive"]["expected_distinct_answers"], 3)
        self.assertGreater(
            result["adaptive"]["expected_exact_answers_fixed_order"],
            result["fixed"]["expected_exact_answers_fixed_order"],
        )
        self.assertLessEqual(result["adaptive"]["worst_guessing_gain"], float(CAP))
        self.assertLessEqual(
            result["adaptive"]["max_expected_guessing_gain"],
            result["adaptive"]["worst_guessing_gain"],
        )
        self.assertLessEqual(result["adaptive"]["max_conditional_error_minutes"], 30)


class SessionTests(unittest.TestCase):
    def test_running_app_receives_oxygen_only_in_the_detailed_report(self):
        state = Session().state()
        detailed = state["reports"]["recent-exact"]
        rounded = state["reports"]["recent-rounded"]
        self.assertEqual(state["audience"], "Half-marathon training app")
        self.assertIn("obstructive sleep apnea", state["protected_fact"])
        self.assertEqual(detailed["value"], f"6h 40m · {sum(train_demo().profile.oxygen_dips)} oxygen dips")
        self.assertTrue(any("oximetry" in source for source in detailed["sources"]))
        self.assertFalse(any("oximetry" in source for source in rounded["sources"]))
        self.assertEqual(rounded["value"], "7h 00m")
        self.assertEqual(len(state["awakenings"]), 14)

    def test_releases_are_gated_and_retries_reuse_receipt(self):
        session = Session()
        with self.assertRaises(PermissionError):
            session.share("recent-exact")
        self.assertEqual(len(session.receipts), 1)
        session.share("recent-rounded")
        session.share("recent-rounded")
        self.assertEqual(len(session.receipts), 2)
        self.assertEqual(session.receipts[-1]["entry"]["answer"], "7h 00m")
        self.assertTrue(session.verify(deepcopy(session.receipts)))

    def test_higher_cap_permits_exact_and_accounts_for_observed_result(self):
        session = Session(Fraction(29, 20))
        session.share("recent-exact")
        self.assertAlmostEqual(session.state()["current_gain"], float(Fraction(143, 103)))

    def test_verifier_rejects_modified_deleted_and_foreign_receipts(self):
        session = Session()
        session.share("recent-rounded")
        changed = deepcopy(session.receipts)
        changed[-1]["entry"]["answer"] = "9h 00m"
        self.assertFalse(session.verify(changed))
        self.assertFalse(session.verify(session.receipts[:1]))
        self.assertFalse(session.verify(session.receipts[::-1]))
        other = Session()
        other.share("recent-rounded")
        self.assertFalse(session.verify(other.receipts))


if __name__ == "__main__":
    unittest.main()
