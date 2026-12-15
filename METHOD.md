<!-- SPDX-License-Identifier: MIT -->
# Model and verification

## 1. Synthetic population

Let $S\in\{0,1\}$ denote whether the synthetic patient's record contains a diagnosis. Let $R\in\{0,1\}$ be the recent sleep feature. The prior has $P(S=1)=1/2$ and $P(R=S\mid S)=11/20$. The previous week’s mean $B$ is independently uniform on $\{420,480\}$ minutes. The recent mean is $B+20(1-2R)$. These are model parameters for a synthetic experiment.

Each of five clients votes for the classification rule that predicts its local label from its sleep feature. The focal patient's vote is $U=\mathbf{1}\{R=S\}$. The other clients vote independently and fairly. The released model $M$ is the majority rule with probability $9/10$ and its opposite otherwise. If the focal vote is $u$, then

$$
P(M=u\mid U=u)=\tfrac12+\tfrac{6}{16}(\tfrac9{10}-\tfrac12)=\tfrac{13}{20}.
$$

The term $6/16$ is the probability that the other four votes tie. The simulation additively shares each vote modulo 257 between two share holders. The aggregator receives the sum and applies randomized response. For replacement of one participant and one published model, $\epsilon=\ln 9$ bounds the likelihood ratio of either published result. The guarantee assumes noncolluding share holders and a trusted aggregator for the noise step. The illustrated session uses deterministic randomness. The benchmark marginalizes over all possible random draws.

## 2. Leakage and the release condition

The observer sees the shared model and reports available through the twin. Write $T$ for the transcript. With unit reward for a correct guess, the prior and expected posterior vulnerabilities are

$$
V_0=\max_s P(S=s),\qquad V(T)=\sum_t\max_s P(S=s,T=t).
$$

The expected multiplicative gain is $V(T)/V_0$. With one release, the observer's success is $1/2$ for the model and $11/20$ for the exact sleep report. The report identifies $R$. Given $R$ and $M$, predicting $S$ according to the published rule succeeds with probability $13/20$. The maximum posterior success is $143/206$.

For an observed history $t$, release a candidate answer $A$ only if

$$
\max_{a : P(A=a\mid T=t)>0}\max_s\frac{P(S=s\mid T=t,A=a)}{V_0}\le c,
$$

where $c=5/4$ in the default experiment. The decision uses the public history and proposed query for all possible answers. Thus every accepted extension of an admissible history is also admissible. A refusal determined by the public rule adds no evidence under this observation model. Repeating an identical query reuses its receipt. A faithful description of the released model is determined by $M$. A personalized score can also depend on $R$ and is evaluated as a new disclosure.

## 3. Enumeration and receipts

The benchmark enumerates the joint distribution of $(S,R,B,M)$ in 16 worlds with rational probabilities. It checks every reachable prefix under each ordering of the three sleep questions. For the utility comparison, it reports the expected number of questions answered, the expected number of exact answers under a fixed request order, and the largest conditional mean absolute error. It uses a 30-minute mean error target.

A local Python process simulates the phone. A session HMAC key authenticates the released value, recipient, actual provenance, model version, current cap, guessing gain and preceding receipt. Verification checks the current checkpoint and replays the release policy on the authenticated transcript. The browser views the patient's private drafts. The recipient channel contains the public model and approved report values. The proof is conditional on the finite model and stated observations. The simulated sessions and keys reside in memory.

## References

1. Kawamoto, Chatzikokolakis and Palamidessi. [On the compositionality of quantitative information flow](https://lmcs.episciences.org/3860).
2. Boreale and Pampaloni. [Quantitative information flow under generic leakage functions and adaptive adversaries](https://lmcs.episciences.org/1606).
3. Kairouz, Liu and Steinke. [The distributed discrete Gaussian mechanism for federated learning with secure aggregation](https://proceedings.mlr.press/v139/kairouz21a.html).
4. [Digital phenotyping in bipolar disorder using longitudinal Fitbit data](https://pubmed.ncbi.nlm.nih.gov/39397313/), which motivates the choice of a synthetic sleep example.
