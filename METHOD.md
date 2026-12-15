<!-- SPDX-License-Identifier: MIT -->
# Model and verification

## 1. Synthetic population and federated fit

Let $S\in\{0,1\}$ denote whether the runner's simulated home sleep-test record contains an obstructive sleep apnea diagnosis. Let $R\in\{0,1\}$ indicate whether the synthetic number of overnight oxygen dips over the recent week exceeds the configured threshold. We use $P(S=1)=1/2$ and $P(R=S\mid S)=11/20$. The previous week’s mean $B$ is independently uniform on $\{420,480\}$ minutes. The recent mean is $B+20(1-2R)$. Nightly durations, awakenings, and oxygen counts are generated from fixed templates. These parameters specify a finite experiment and have no diagnostic interpretation. The diagnosis label comes from the simulated clinic record. [Oximetry study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6611093/) · [AASM diagnostic-testing guideline](https://www.aasm.org/resources/clinicalguidelines/diagnostic-testing-osa.pdf)

Each client computes the gradient for one-feature logistic regression without an intercept at coefficient zero. With feature $x=2R-1$, the gradient is $(1/2-S)x$. The focal client encodes the sign of its descent step as $U=\mathbf{1}\{R=S\}$. Four other clients contribute independent fair bits. Each bit is split additively modulo 257 between two simulated share holders. The aggregator recovers the sum and uses the sign of the aggregate descent step as the quantized coefficient, with magnitude fixed at one. The released coefficient $M$ has that sign with probability $9/10$ and the opposite sign otherwise. Writing the sign as a bit, the probability of agreement with the focal contribution is

$$
P(M=u\mid U=u)=\tfrac12+\tfrac{6}{16}(\tfrac9{10}-\tfrac12)=\tfrac{13}{20}.
$$

The term $6/16$ is the probability that the other four signs tie. For replacement of one participant and one published model, $\epsilon=\ln 9$ bounds the likelihood ratio of either published result. The guarantee assumes noncolluding share holders and a trusted aggregator for the noise step. The illustrated session uses deterministic randomness. The benchmark marginalizes over all possible random draws.

## 2. Leakage and the release condition

The half-marathon training app can see the released coefficient and the reports approved for it. The detailed weekly recovery report includes exact mean sleep duration and the total number of simulated overnight oxygen dips. The rounded version gives only the sleep mean to the nearest hour.

With unit reward for guessing $S$ correctly, the prior and expected posterior vulnerabilities are

$$
V_0=\max_s P(S=s),\qquad V(T)=\sum_t\max_s P(S=s,T=t).
$$

The expected multiplicative gain is $V(T)/V_0$. With one release, the observer's success is $1/2$ for the model and $11/20$ for the detailed report. The detailed report identifies $R$ in the synthetic model. With $R$ and $M$, predicting $S$ according to the published coefficient succeeds with probability $13/20$. The maximum posterior success is $143/206$.

For an observed history $t$, release a candidate answer $A$ only if

$$
\max_{a : P(A=a\mid T=t)>0}\max_s\frac{P(S=s\mid T=t,A=a)}{V_0}\le c,
$$

where $c=5/4$ in the default experiment. This sufficient condition bounds expected gain by bounding it for each possible outcome. The decision uses the public history and proposed query for all possible answers. Every accepted extension of an admissible history is also admissible. A refusal determined by the public rule adds no evidence under this observation model. Repeating an identical query reuses its receipt. A description of the published coefficient is determined by $M$. A personalized score depends on the runner’s private oximetry and enters as another observation.

## 3. Enumeration and receipts

The benchmark enumerates $(S,R,B,M)$ in 16 worlds with rational probabilities. It checks every reachable prefix under each ordering of the three sleep questions. Backward evaluation gives the largest expected guessing gain when the app can pick the next question or stop after each observation. The utility comparison reports the expected number of questions answered, the expected number of exact answers under a fixed request order, and the largest conditional mean absolute error for sleep duration. The error target is 30 minutes.

A local Python process simulates the phone. A session HMAC key authenticates the released value, recipient, actual provenance, model version, current cap, guessing gain, and preceding receipt. The model receipt includes its training rule and randomized-response parameter. Verification checks the current checkpoint and replays the release policy on the authenticated transcript. The browser represents the runner's private view. The bound applies to the finite synthetic model and its stated observation channel.

## References

1. Kawamoto, Chatzikokolakis and Palamidessi. [On the compositionality of quantitative information flow](https://lmcs.episciences.org/3860).
2. Boreale and Pampaloni. [Quantitative information flow under generic leakage functions and adaptive adversaries](https://lmcs.episciences.org/1606).
3. Kairouz, Liu and Steinke. [The distributed discrete Gaussian mechanism for federated learning with secure aggregation](https://proceedings.mlr.press/v139/kairouz21a.html).
4. [Example of a fitness coaching product using sleep trends](https://blog.google/products-and-platforms/products/google-health/google-health-coach/).
