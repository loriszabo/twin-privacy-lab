<!-- SPDX-License-Identifier: MIT -->
# Compositional leakage in a digital health twin

A runner training for a half-marathon shares weekly recovery reports with a running app. The runner's twin uses the obstructive sleep apnea diagnosis from an earlier home sleep test to help train a shared model. The clinic record stays on the simulated phone. We ask how well the running app can guess the diagnosis when it sees both the model and a report that includes overnight oxygen patterns.

## Result

Let the prior probability of each diagnosis label be 1/2. Under a unit reward for guessing the label correctly, exact enumeration gives the following probabilities.

| Observation | Expected guessing success | Maximum posterior success |
| --- | ---: | ---: |
| None | 1/2 | 1/2 |
| Shared model | 1/2 | 1/2 |
| Detailed recovery report | 11/20 | 11/20 |
| Both releases | 13/20 | 143/206 |

The joint release has an expected guessing gain of 1.30 and a maximum gain of approximately 1.388. At a limit of 1.25, the example replaces a report containing the exact sleep mean and total oxygen dips with a report containing only the rounded sleep mean.

The benchmark measures expected gain over adaptive requests and the worst posterior gain of any reachable transcript. The demo applies 1.25 to the worst posterior gain, which also bounds expected gain. Both policies answer all three sleep questions within the error target in this example. The adaptive policy sometimes preserves exact detail. [Model and assumptions](METHOD.md)

## Reproduction

Python 3.10 or later. No third-party packages are required.

```bash
python app.py --benchmark
python -m unittest discover -s tests -v
```

For the worked example, run `python app.py` and open [127.0.0.1:8000](http://127.0.0.1:8000). The page contains the exact channel table, a release check for each candidate report, and verification of the receipt history. [Screenshot of the local page](docs/simulator.png)

The complete [synthetic model](data/scenario.json) contains sleep duration, awakenings, simulated overnight oxygen dips, and a home sleep-test diagnosis label. Five simulated clients contribute to a single quantized logistic regression step via additive secret sharing. The federated clients, share holders, and phone run in one process. The bound is conditional on the specified prior, channel, and recipient transcript.

Code and documentation are [MIT](LICENSE). The [synthetic configuration](data/scenario.json) is [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and the screenshot is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
