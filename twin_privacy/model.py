# SPDX-License-Identifier: MIT
"""Finite channels for the synthetic twin and its federated classifier."""

import json
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import comb
from pathlib import Path
from random import Random

SCENARIO = json.loads((Path(__file__).resolve().parents[1] / "data/scenario.json").read_text())
BASELINES = tuple(SCENARIO["baseline_minutes"])
CHANGE = SCENARIO["weekly_change_minutes"]
BACKGROUND = SCENARIO["background_clients"]
TRUTHFUL = Fraction(SCENARIO["truthful_model_release_probability"])
PRIOR = tuple(Fraction(SCENARIO["prior"][name]) for name in ("diagnosis_absent", "diagnosis_recorded"))
SHORTER = tuple(
    Fraction(SCENARIO["shorter_sleep_probability"][name])
    for name in ("diagnosis_absent", "diagnosis_recorded")
)
CAP = Fraction(SCENARIO["guessing_gain_cap"])
ERROR_TARGET = SCENARIO["sleep_error_target_minutes"]
MODEL_VERSION = "sleep-rule-v1"


@dataclass(frozen=True)
class Profile:
    diagnosis: bool
    shorter: bool
    baseline: int

    @property
    def recent(self):
        return self.baseline + (-CHANGE if self.shorter else CHANGE)

    @property
    def vote(self):
        # Each client fits one of two rules by comparing its feature and label.
        return int(self.shorter == self.diagnosis)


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
    "recent": ("Recent sleep", "How long did I sleep on average this week?"),
    "previous": ("Previous sleep", "How long did I sleep on average last week?"),
    "change": ("Week-to-week change", "How much did my average sleep change?"),
}

REPORTS = {
    report.key: report
    for report in (
        Report("recent-exact", "recent", "Exact average", "Shares the mean to the minute.",
               ("Wearable · nights 8–14",), "Exact minutes"),
        Report("recent-rounded", "recent", "Rounded average", "Rounds the mean to the nearest hour.",
               ("Wearable · nights 8–14",), "Nearest hour"),
        Report("previous-exact", "previous", "Exact average", "Shares the previous week's mean to the minute.",
               ("Wearable · nights 1–7",), "Exact minutes"),
        Report("previous-rounded", "previous", "Rounded average", "Rounds the previous week's mean to the nearest hour.",
               ("Wearable · nights 1–7",), "Nearest hour"),
        Report("change-exact", "change", "Exact change", "Shares the direction and size of the change.",
               ("Wearable · nights 1–7", "Wearable · nights 8–14"), "Exact minutes"),
        Report("change-rounded", "change", "Change band", "Shares change rounded to the nearest hour.",
               ("Wearable · nights 1–7", "Wearable · nights 8–14"), "Nearest hour"),
        Report("model-score", "model", "Personal model score", "Runs the shared rule on the latest private sleep data.",
               ("Published cohort model", "Wearable · nights 8–14"), "Binary score"),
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
        return int(world.model == world.profile.shorter)
    if key == "model-text":
        return int(world.model)
    value = exact_value(world.profile, report.question)
    return 60 * ((value + 30) // 60) if key.endswith("rounded") else value


def report_label(key, value):
    if key == "model-score":
        return "Flag raised" if value else "No flag"
    if key == "model-text":
        return "Sleep feature retained" if value else "Sleep feature inverted"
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
    for diagnosis, shorter, baseline in product((False, True), (False, True), BASELINES):
        profile = Profile(diagnosis, shorter, baseline)
        probability_shorter = SHORTER[diagnosis] if shorter else 1 - SHORTER[diagnosis]
        mass = PRIOR[diagnosis] * probability_shorter / len(BASELINES)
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
    error = sum(
        (world.mass * abs(report_value(world, key) - exact_value(world.profile, question))
         for world in rows),
        Fraction(0),
    )
    return error / total(rows)


def train_demo():
    """Execute one synthetic federated fit with two simulated share holders.

    This deterministic sample is for the interface. The channel analysis
    integrates all background votes and randomized-response outcomes.
    """
    example = SCENARIO["demo_profile"]
    profile = Profile(example["diagnosis_recorded"], example["shorter_sleep"], example["baseline_minutes"])
    rng = Random(SCENARIO["demo_seed"])
    votes = [profile.vote] + [rng.randrange(2) for _ in range(BACKGROUND)]
    modulus = 257
    first = [rng.randrange(modulus) for _ in votes]
    second = [(vote - share) % modulus for vote, share in zip(votes, first)]
    aggregate = (sum(first) % modulus + sum(second) % modulus) % modulus
    majority = 2 * aggregate > len(votes)
    released = majority if rng.randrange(TRUTHFUL.denominator) < TRUTHFUL.numerator else not majority
    return World(profile, released, Fraction(1))
