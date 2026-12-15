<!-- SPDX-License-Identifier: MIT -->
# Twin Privacy Lab

An interactive, reproducible example of **verifiable cumulative privacy for a personal digital health twin**. One synthetic patient helps learn a shared sleep model and later answers a sleep reviewer's question. The twin checks how much the reviewer could learn about the patient's diagnosis from the model and the answer together.

![Twin Privacy Lab simulator showing an exact sleep report above the privacy limit and a rounded alternative](docs/simulator.png)

## Run locally

Requires **Python 3.10+** and a browser. The demo uses the Python standard library and runs without a package install, API key, or external service.

```bash
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). If that port is in use, run `python app.py --port 8001`.

1. At the default **1.25×** disclosure limit, preview the exact recent sleep average. The phone simulator blocks it and offers a rounded alternative.
2. Share the rounded report and verify its receipt. Then try **Model-assisted answer** to see how a prediction that reads the local data differs from a description of the published model.
3. Open **Benchmark** for exact leakage and utility comparisons. Changing the limit restarts the scenario, so earlier releases never silently inherit a different limit.

Run the grant benchmark and the tests independently of the browser:

```bash
python app.py --benchmark
python -m unittest discover -s tests -v
```

## Research question

Can a patient's on-device digital twin verify a bound on what someone can infer about a sensitive fact from both the federated model that the patient helped train and the personalized answers the twin shares over time?

## What the simulator demonstrates

| What the reviewer can observe | Expected probability of a correct guess | Worst probability over possible outputs |
| --- | ---: | ---: |
| Prior information alone | 50% | 50% |
| Shared model | 50% | 50% |
| Exact sleep report | 55% | 55% |
| Shared model and exact sleep report | 65% | 69.42% |

The shared model learns whether a wearable feature tends to agree with or invert a synthetic diagnosis label. That learned rule tells a reviewer how to interpret the later sleep report. The joint result is **1.30× expected guessing gain** and **1.39× worst-case guessing gain**. The first is standard multiplicative *g*-leakage with a unit reward for correct guesses. The second is the more conservative threshold used by the demo gate.

For each candidate, the gate conditions on everything this reviewer has already observed, considers **every possible answer**, and releases only if all resulting posterior guessing probabilities stay at or below the cap. A policy decision to offer or refuse an output depends on the public transcript and request. The patient's realized answer does not drive that decision. The gate therefore preserves the bound after every accepted prefix, including when a reviewer adapts follow-up questions. See [METHOD.md](METHOD.md) for the calculation and assumptions.

The exhaustive benchmark compares always rounding to choosing the most precise permitted answer at the same cap and 30-minute mean error target. **Both policies answer all three questions in this example.** The adaptive policy sometimes releases exact detail. This is a feasibility demonstration and does not establish a utility advantage on clinical data.

## Files

- `data/scenario.json` contains the complete synthetic data-generating assumptions.
- `twin_privacy/model.py` enumerates the joint channel using exact rational arithmetic and simulates one federated fit.
- `twin_privacy/benchmark.py` enumerates reachable disclosure prefixes and compares the policies.
- `twin_privacy/session.py` implements the local release gate and authenticated, chained receipts.
- `twin_privacy/static/` contains the local browser interface. `app.py` serves it.

The repository uses [MIT](LICENSE) for its code and documentation. The [synthetic scenario](data/scenario.json) is [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and the screenshot is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The example contains no real patient data.
