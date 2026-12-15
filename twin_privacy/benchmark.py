# SPDX-License-Identifier: MIT
"""Exhaustive benchmark for the exact public-transcript release policy."""

from fractions import Fraction

from .model import (
    CAP, ERROR_TARGET, PRIOR, QUESTIONS, allowed, channel_metrics,
    mean_absolute_error, partition, report_value, total, vulnerability, worlds,
)


def overlap_metrics(rows):
    observables = {
        "model": lambda world: world.model,
        "report": lambda world: report_value(world, "recent-exact"),
        "joint": lambda world: (world.model, report_value(world, "recent-exact")),
    }
    return {
        label: {"expected": expected, "worst": worst}
        for label, observable in observables.items()
        for expected, worst in (channel_metrics(rows, observable),)
    }


def evaluate_policy(rows, cap, fixed=False):
    """Enumerate possible orderings and answers, with stopping at every prefix.

    A recipient can choose the next question separately at each observed node.
    Repeating a question is a deterministic replay and cannot refine the posterior.
    """
    def visit(group, remaining):
        nonlocal nodes, blocked, max_error, worst
        nodes += 1
        worst = max(worst, vulnerability(group))
        if vulnerability(group) > cap * max(PRIOR):
            raise AssertionError("A reachable disclosure exceeded the certified cap")
        max_answers = Fraction(0)
        max_expected_success = vulnerability(group)
        for question in remaining:
            options = [f"{question}-rounded"] if fixed else [f"{question}-exact", f"{question}-rounded"]
            choices = [
                key for key in options
                if allowed(group, key, cap) and mean_absolute_error(group, key) <= ERROR_TARGET
            ]
            if not choices:
                blocked += 1
                continue
            key = choices[0]
            max_error = max(max_error, mean_absolute_error(group, key))
            children = partition(group, lambda world: report_value(world, key))
            other_questions = tuple(q for q in remaining if q != question)
            # If requests are adaptive, terminal positions depend on the choice at each node.
            outcomes = [(total(child) / total(group), visit(child, other_questions))
                        for child in children.values()]
            count = sum(mass * (1 + answers) for mass, (answers, _) in outcomes)
            success = sum(mass * success for mass, (_, success) in outcomes)
            max_answers = max(max_answers, count)
            max_expected_success = max(max_expected_success, success)
        return max_answers, max_expected_success

    def replay(group, remaining):
        """Average precision and error for the same fixed request order."""
        if not remaining:
            return Fraction(0), Fraction(0)
        question, *rest = remaining
        options = [f"{question}-rounded"] if fixed else [f"{question}-exact", f"{question}-rounded"]
        for key in options:
            error = mean_absolute_error(group, key)
            if allowed(group, key, cap) and error <= ERROR_TARGET:
                children = partition(group, lambda world: report_value(world, key))
                outcomes = [(total(child) / total(group), replay(child, rest))
                            for child in children.values()]
                exact = int(key.endswith("-exact")) + sum(mass * value[0] for mass, value in outcomes)
                return exact, error + sum(mass * value[1] for mass, value in outcomes)
        return replay(group, rest)

    nodes = blocked = 0
    worst = max_error = Fraction(0)
    model_groups = partition(rows, lambda world: world.model).values()
    outcomes = [(total(group), visit(group, tuple(QUESTIONS))) for group in model_groups]
    expected_answers = sum(mass * answers for mass, (answers, _) in outcomes)
    expected_success = sum(mass * success for mass, (_, success) in outcomes)
    precision = [(total(group), replay(group, tuple(QUESTIONS))) for group in model_groups]
    return {
        "nodes_checked": nodes,
        "blocked_requests": blocked,
        "worst_guessing_gain": float(worst / max(PRIOR)),
        "max_expected_guessing_gain": float(expected_success / max(PRIOR)),
        "max_conditional_error_minutes": float(max_error),
        "expected_distinct_answers": float(expected_answers),
        "expected_exact_answers_fixed_order": float(sum(mass * value[0] for mass, value in precision)),
        "expected_total_error_minutes_fixed_order": float(sum(mass * value[1] for mass, value in precision)),
    }


def run_benchmark():
    rows = worlds()
    stages = overlap_metrics(rows)
    return {
        "synthetic_worlds": len(rows),
        "baseline_guess_probability": float(max(PRIOR)),
        "cap": float(CAP),
        "error_target_minutes": ERROR_TARGET,
        "unguarded": {
            name: {
                "expected_guess_probability": float(metrics["expected"]),
                "worst_guess_probability": float(metrics["worst"]),
                "expected_guess_fraction": str(metrics["expected"]),
                "worst_guess_fraction": str(metrics["worst"]),
                "expected_gain": float(metrics["expected"] / max(PRIOR)),
                "worst_gain": float(metrics["worst"] / max(PRIOR)),
            }
            for name, metrics in stages.items()
        },
        "fixed": evaluate_policy(rows, CAP, fixed=True),
        "adaptive": evaluate_policy(rows, CAP),
    }
