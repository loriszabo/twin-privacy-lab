# SPDX-License-Identifier: MIT
"""Finite channels for the synthetic twin and its federated classifier."""

import json
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import comb, exp
from pathlib import Path
from random import Random

SCENARIO = json.loads((Path(__file__).resolve().parents[1] / "data/scenario.json").read_text())
BASELINES = tuple(SCENARIO["baseline_minutes"])
CHANGE = SCENARIO["weekly_change_minutes"]
BACKGROUND = SCENARIO["background_clients"]
TRUTHFUL = Fraction(SCENARIO["truthful_model_release_probability"])
PRIOR = tuple(Fraction(SCENARIO["prior"][name]) for name in ("diagnosis_absent", "diagnosis_recorded"))
VARIABLE_OXYGEN = tuple(
    Fraction(SCENARIO["variable_oxygen_probability"][name])
    for name in ("diagnosis_absent", "diagnosis_recorded")
)
CAP = Fraction(SCENARIO["guessing_gain_cap"])
ERROR_TARGET = SCENARIO["sleep_error_target_minutes"]
MODEL_VERSION = "oxygen-logistic-v1"


@dataclass(frozen=True)
class Profile:
    diagnosis: bool
    variable_oxygen: bool
    baseline: int

    @property
    def recent(self):
        return self.baseline + (-CHANGE if self.variable_oxygen else CHANGE)

    @property
    def oxygen_dips(self):
        return SCENARIO["current_week_oxygen_dips"][self.pattern]

    @property
    def pattern(self):
        return "variable" if self.variable_oxygen else "steady"

    @property
    def oxygen_feature(self):
        return sum(self.oxygen_dips) >= SCENARIO["oxygen_feature_threshold"]

    @property
    def vote(self):
        # With x in {-1, +1}, the zero-initialized logistic gradient is
        # (1/2 - label) * x. The bit encodes the sign of the descent step.
        feature = 2 * int(self.oxygen_feature) - 1
        gradient = (Fraction(1, 2) - self.diagnosis) * feature
        return int(gradient < 0)


@dataclass(frozen=True)
class World:
    profile: Profile
    model: bool
    mass: Fraction


@dataclass(frozen=True)
class Report:
    key: str
    question: str
    name: str
    description: str
    records: tuple
    granularity: str


QUESTIONS = {
    "recent": ("Weekly recovery report", "What did the runner's sleep and overnight oxygen look like this week?"),
    "previous": ("Previous sleep", "How long did the runner sleep on average last week?"),
    "change": ("Week-to-week change", "How much did the runner's average sleep change?"),
}

REPORTS = {
    report.key: report
    for report in (
        Report("recent-exact", "recent", "Detailed recovery report",
               "Shares the exact sleep mean and total simulated overnight oxygen dips.",
               ("Wearable sleep logs · nights 8–14", "Wearable oximetry · nights 8–14"), "Exact sleep and oxygen"),
        Report("recent-rounded", "recent", "Rounded sleep report", "Shares the sleep mean rounded to the nearest hour.",
               ("Wearable sleep logs · nights 8–14",), "Nearest hour"),
        Report("previous-exact", "previous", "Exact average", "Shares the previous week's mean to the minute.",
               ("Wearable · nights 1–7",), "Exact minutes"),
        Report("previous-rounded", "previous", "Rounded average", "Rounds the previous week's mean to the nearest hour.",
               ("Wearable · nights 1–7",), "Nearest hour"),
        Report("change-exact", "change", "Exact change", "Shares the direction and size of the change.",
               ("Wearable · nights 1–7", "Wearable · nights 8–14"), "Exact minutes"),
        Report("change-rounded", "change", "Change band", "Shares change rounded to the nearest hour.",
               ("Wearable · nights 1–7", "Wearable · nights 8–14"), "Nearest hour"),
        Report("model-score", "model", "Personal model score", "Applies the shared logistic model to private oximetry.",
               ("Published cohort model", "Wearable oximetry · nights 8–14"), "Synthetic score"),
        Report("model-text", "model", "Model description", "Describes the already published classifier.",
               ("Published cohort model",), "Text"),
    )
}


def exact_value(profile, question):
    if question == "recent":
        return profile.recent
    if question == "previous":
        return profile.baseline
    if question == "change":
        return profile.recent - profile.baseline
    raise ValueError(f"Unknown question: {question}")


def report_value(world, key):
    report = REPORTS[key]
    if key == "model-score":
        return int(world.model == world.profile.oxygen_feature)
    if key == "model-text":
        return int(world.model)
    value = exact_value(world.profile, report.question)
    if key == "recent-exact":
        return value, sum(world.profile.oxygen_dips)
    return 60 * ((value + 30) // 60) if key.endswith("rounded") else value


def report_label(key, value):
    if key == "model-score":
        coefficient = 1 if value else -1
        return f"{1 / (1 + exp(-coefficient)):.3f} (synthetic)"
    if key == "model-text":
        return "Oxygen coefficient +1" if value else "Oxygen coefficient −1"
    if key == "recent-exact":
        minutes, dips = value
        return f"{minutes // 60}h {minutes % 60:02d}m · {dips} oxygen dips"
    if key == "change-rounded" and value == 0:
        return "Within 30 min"
    if REPORTS[key].question == "change":
        return f"{value:+d} min"
    return f"{value // 60}h {value % 60:02d}m"


def model_probability(vote):
    """Marginalize the other clients' independent fair local votes exactly."""
    probability = Fraction(0)
    for count in range(BACKGROUND + 1):
        mass = Fraction(comb(BACKGROUND, count), 2**BACKGROUND)
        majority = 2 * (count + vote) > BACKGROUND + 1
        probability += mass * (TRUTHFUL if majority else 1 - TRUTHFUL)
    return probability


def worlds():
    result = []
    for diagnosis, variable, baseline in product((False, True), (False, True), BASELINES):
        profile = Profile(diagnosis, variable, baseline)
        probability_variable = VARIABLE_OXYGEN[diagnosis] if variable else 1 - VARIABLE_OXYGEN[diagnosis]
        mass = PRIOR[diagnosis] * probability_variable / len(BASELINES)
        probability_model = model_probability(profile.vote)
        result.extend((
            World(profile, True, mass * probability_model),
            World(profile, False, mass * (1 - probability_model)),
        ))
    return tuple(result)


def partition(rows, observe):
    groups = defaultdict(list)
    for world in rows:
        groups[observe(world)].append(world)
    return groups


def total(rows):
    return sum((world.mass for world in rows), Fraction(0))


def diagnosis_probability(rows):
    return total(world for world in rows if world.profile.diagnosis) / total(rows)


def vulnerability(rows):
    """Optimal one-guess gain under the unit reward for correct guesses."""
    probability = diagnosis_probability(rows)
    return max(probability, 1 - probability)


def channel_metrics(rows, observe):
    """Expected and maximum posterior vulnerability after a proposed output."""
    groups = partition(rows, observe)
    weight = total(rows)
    posteriors = [(total(group) / weight, vulnerability(group)) for group in groups.values()]
    return (
        sum((mass * value for mass, value in posteriors), Fraction(0)),
        max(value for _, value in posteriors),
    )


def allowed(rows, key, cap=CAP):
    # This decision uses the whole public posterior, not the actual private report.
    _, worst = channel_metrics(rows, lambda world: report_value(world, key))
    return worst <= cap * max(PRIOR)


def mean_absolute_error(rows, key):
    question = REPORTS[key].question
    if question == "model":
        return Fraction(0)
    error = Fraction(0)
    for world in rows:
        value = report_value(world, key)
        minutes = value[0] if key == "recent-exact" else value
        error += world.mass * abs(minutes - exact_value(world.profile, question))
    return error / total(rows)


def train_demo():
    """Execute one synthetic federated fit with two simulated share holders.

    This deterministic sample is for the interface. The channel analysis
    integrates all background votes and randomized-response outcomes.
    """
    example = SCENARIO["demo_profile"]
    profile = Profile(example["diagnosis_recorded"], example["variable_oxygen"], example["baseline_minutes"])
    rng = Random(SCENARIO["demo_seed"])
    votes = [profile.vote] + [rng.randrange(2) for _ in range(BACKGROUND)]
    modulus = 257
    first = [rng.randrange(modulus) for _ in votes]
    second = [(vote - share) % modulus for vote, share in zip(votes, first)]
    aggregate = (sum(first) % modulus + sum(second) % modulus) % modulus
    mean_gradient = Fraction(len(votes) - 2 * aggregate, 2 * len(votes))
    positive_coefficient = mean_gradient < 0
    truthful = rng.randrange(TRUTHFUL.denominator) < TRUTHFUL.numerator
    released = positive_coefficient if truthful else not positive_coefficient
    return World(profile, released, Fraction(1))
