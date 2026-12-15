# SPDX-License-Identifier: MIT
"""In-memory phone simulation with an authenticated disclosure history."""

import hashlib
import hmac
import json
from dataclasses import dataclass, field
from fractions import Fraction
from secrets import token_bytes

from .model import (
    BACKGROUND, CAP, MODEL_VERSION, PRIOR, QUESTIONS, REPORTS, SCENARIO, TRUTHFUL,
    World, allowed,
    channel_metrics, diagnosis_probability, mean_absolute_error, report_label,
    report_value, train_demo, vulnerability, worlds,
)

CAPS = {str(float(value)): value for value in (Fraction(23, 20), CAP, Fraction(29, 20))}
AUDIENCE = SCENARIO["recipient"]
PRIOR_GAIN = max(PRIOR)
GENESIS = "0" * 64


def receipt_mac(key, entry):
    data = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hmac.new(key, data, hashlib.sha256).hexdigest()


@dataclass
class Session:
    cap: Fraction = CAP
    example: World = field(default_factory=train_demo, init=False)
    key: bytes = field(default_factory=lambda: token_bytes(32), init=False)
    receipts: list = field(default_factory=list, init=False)
    rows: tuple = field(init=False)

    def __post_init__(self):
        self.rows = tuple(row for row in worlds() if row.model == self.example.model)
        self.add_receipt(
            "Federated oxygen model published",
            "model",
            report_label("model-text", int(self.example.model)),
            ("Wearable oximetry · nights 8–14", "Home sleep test · clinic diagnosis", "Federated cohort"),
        )

    def add_receipt(self, title, action, rendered_answer, sources):
        entry = {
            "number": len(self.receipts) + 1,
            "model_version": MODEL_VERSION,
            "action": action,
            "title": title,
            "answer": rendered_answer,
            "recipient": AUDIENCE,
            "sources": list(sources),
            "disclosure_limit": str(self.cap),
            "worst_remaining_guessing_gain": str(vulnerability(self.rows) / PRIOR_GAIN),
            "previous": self.receipts[-1]["mac"] if self.receipts else GENESIS,
        }
        if action == "model":
            entry["training"] = {
                "estimator": "one-feature logistic regression, quantized sign of one gradient step",
                "participants": BACKGROUND + 1,
                "truthful_release_probability": str(TRUTHFUL),
                "pure_replacement_dp_likelihood_ratio": str(TRUTHFUL / (1 - TRUTHFUL)),
            }
        self.receipts.append({"entry": entry, "mac": receipt_mac(self.key, entry)})

    def preview(self, key):
        report = REPORTS[key]
        expected, worst = channel_metrics(self.rows, lambda row: report_value(row, key))
        return {
            "id": key,
            "name": report.name,
            "description": report.description,
            "granularity": report.granularity,
            "sources": list(report.records),
            "value": report_label(key, report_value(self.example, key)),
            "expected_gain": float(expected / PRIOR_GAIN),
            "worst_gain": float(worst / PRIOR_GAIN),
            "worst_guess_fraction": str(worst),
            "error_minutes": float(mean_absolute_error(self.rows, key)),
            "allowed": worst <= self.cap * PRIOR_GAIN,
            "shared": any(receipt["entry"]["action"] == key for receipt in self.receipts),
        }

    def share(self, key):
        if not allowed(self.rows, key, self.cap):
            raise PermissionError("This report exceeds the disclosure limit.")
        if any(receipt["entry"]["action"] == key for receipt in self.receipts):
            return
        report = REPORTS[key]
        value = report_value(self.example, key)
        self.rows = tuple(row for row in self.rows if report_value(row, key) == value)
        if report.question == "model":
            title = report.name
        else:
            title = f"{QUESTIONS[report.question][0]} · {report.granularity.lower()}"
        self.add_receipt(title, key, report_label(key, value), report.records)

    def verify(self, candidate):
        if len(candidate) != len(self.receipts):
            return False
        previous = GENESIS
        for number, item in enumerate(candidate, 1):
            if not isinstance(item, dict):
                return False
            entry, mac = item.get("entry"), item.get("mac")
            if not isinstance(entry, dict) or not isinstance(mac, str) or not mac.isascii():
                return False
            if entry.get("number") != number or entry.get("previous") != previous:
                return False
            if not hmac.compare_digest(receipt_mac(self.key, entry), mac):
                return False
            previous = mac
        if not hmac.compare_digest(previous, self.receipts[-1]["mac"]):
            return False
        return self.replay(candidate)

    def replay(self, candidate):
        """Check each authenticated event against the exact release policy."""
        rows = tuple(row for row in worlds() if row.model == self.example.model)
        if candidate[0]["entry"]["action"] != "model":
            return False
        for item in candidate:
            entry = item["entry"]
            if entry["recipient"] != AUDIENCE or entry["disclosure_limit"] != str(self.cap):
                return False
            action = entry["action"]
            if action != "model":
                if not allowed(rows, action, self.cap):
                    return False
                value = report_value(self.example, action)
                if entry["answer"] != report_label(action, value):
                    return False
                rows = tuple(row for row in rows if report_value(row, action) == value)
            if entry["worst_remaining_guessing_gain"] != str(vulnerability(rows) / PRIOR_GAIN):
                return False
        return True

    def state(self):
        profile = self.example.profile
        nights = [
            profile.baseline + offset for offset in SCENARIO["previous_week_offsets"]
        ] + [profile.recent + offset for offset in SCENARIO["current_week_offsets"]]
        return {
            "audience": AUDIENCE,
            "protected_fact": SCENARIO["protected_fact"],
            "cap": float(self.cap),
            "current_gain": float(vulnerability(self.rows) / PRIOR_GAIN),
            "diagnosis_probability": float(diagnosis_probability(self.rows)),
            "model_value": report_label("model-text", int(self.example.model)),
            "model_version": MODEL_VERSION,
            "baseline_guess": float(PRIOR_GAIN),
            "diagnosis_recorded": profile.diagnosis,
            "nights": nights,
            "awakenings": (
                SCENARIO["previous_week_awakenings"]
                + SCENARIO["current_week_awakenings"][profile.pattern]
            ),
            "oxygen_dips": SCENARIO["previous_week_oxygen_dips"] + profile.oxygen_dips,
            "questions": [
                {"id": key, "label": labels[0], "question": labels[1],
                 "reports": [report for report in REPORTS if REPORTS[report].question == key]}
                for key, labels in QUESTIONS.items()
            ] + [{"id": "model", "label": "Model-assisted answer",
                  "question": "What would the shared model infer from the runner's recent oxygen pattern?",
                  "reports": ["model-score", "model-text"]}],
            "reports": {key: self.preview(key) for key in REPORTS},
            "receipts": self.receipts,
        }
