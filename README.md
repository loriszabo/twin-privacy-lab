<!-- SPDX-License-Identifier: MIT -->
# Compositional leakage in a digital health twin

A finite, synthetic example of quantitative information flow. A patient's sleep history contributes to a federated model and to a later report. The recipient observes the released model and the report. The problem is to bound what their joint observation reveals about a protected diagnosis.

## Result

Let the prior probability of each diagnosis label be 1/2. Under a unit reward for guessing the label correctly, exact enumeration gives the following probabilities.

| Observation | Expected guessing success | Maximum posterior success |
| --- | ---: | ---: |
| None | 1/2 | 1/2 |
| Shared model | 1/2 | 1/2 |
| Exact sleep report | 11/20 | 11/20 |
| Both releases | 13/20 | 143/206 |

The joint release has an expected guessing gain of 1.30 and a maximum gain of approximately 1.388. At a limit of 1.25, the example rejects the exact average and permits a rounded report.

In the policy comparison, both methods answer all three sleep questions within the error target. Conditioning on the disclosure history allows some reports to be given at exact precision. See [the method](METHOD.md) for definitions, the release condition, and the threat model.

## Reproduction

Python 3.10 or later. No third-party packages are required.

```bash
python app.py --benchmark
python -m unittest discover -s tests -v
```

For the worked example, run `python app.py` and open [127.0.0.1:8000](http://127.0.0.1:8000). The page provides the exact channel table, a release check for each candidate report, and verification of the resulting receipt history. [Screenshot of the local page](docs/simulator.png).

The complete synthetic model is in [data/scenario.json](data/scenario.json). The federated clients, share holders, and phone are simulated in one process. The bound is conditional on the specified prior, channel, and recipient transcript.

Code and documentation are [MIT](LICENSE). The synthetic configuration is [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and the screenshot is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
