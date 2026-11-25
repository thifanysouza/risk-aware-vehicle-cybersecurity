# Defense Q&A

Date: 25 November 2026
Scope: answers grounded in the recorded artifacts. Where evidence is absent,
the answer says so.

## 1. What is the original contribution of this work?

A reproducible cyber-physical evaluation that integrates three SoK-derived
attack classes into one CARLA–CAN testbed and separates detection, protocol
prevention, risk assessment and physical mitigation. The main empirical result
is the contrast between strong protocol prevention and partial risk mitigation,
including a negative result for integrated mitigation once authentication is
present.

## 2. Why use Yes, CARLA CAN?

It already provides CARLA, a virtual CAN bus, a DBC schema, synthetic attacks and
a temporal IDS in a single executable environment. Reusing it avoids inventing a
new simulator and keeps the original MIT-licensed work and credits intact.

## 3. Why these three SoK categories?

They cover three different protected resources: command integrity (I4 replay),
functional availability (A1 ECU disabling) and session/resource availability
(A2 Sybil exhaustion). This gives a broader view than a single attack and allows
defences to be compared by what they protect.

## 4. Do the attacks represent real automotive protocols?

They are **bounded synthetic models** built on the testbed’s DBC and diagnostic
schema. They reproduce the relevant security property (stale command, unauthorized
disablement, identity exhaustion), not a specific production vehicle or complete
automotive protocol stack. This is stated as an external-validity limitation.

## 5. What is the difference between detection and prevention?

Detection observes and alerts; prevention stops the malicious effect before
actuation. E03 detects replay but still applies the command; E04 rejects it
before application. The project evaluates them separately and does not infer
prevention from detection.

## 6. Why does the IDS have false positives?

The temporal detector flags deviations from expected inter-arrival timing and is
not intent-aware. Legitimate timing variation and service-channel traffic can
trigger alerts. E03 precision is 0.24 with FPR 5.05%; E14 precision is 0.75 with
FPR 0.53%. E08 has only one positive event, so its 1.00 precision does not
generalize.

## 7. Why is authentication more effective than mitigation?

Authentication removes the stale command before it reaches the actuator. The
lateral shield acts after an invalid command has already been accepted and can
only reduce the resulting deviation. M03 achieves 95.5% relative reduction;
M04 achieves 31.2% and leaves a 2.15 m residual.

## 8. What is the benefit of the RAIL adaptation?

It provides an interpretable multi-source risk view (CAN, deadline, curvature,
TTC), explicit coverage and a separation between cyber and physical risk. It
helps distinguish an attempted replay with no residual consequence (E04) from a
consequential replay (E02/E03).

## 9. Why not use contextual bandits?

A contextual bandit requires a learning environment, reward signal and
exploration/training budget. The project’s confirmatory goal is a controlled
comparison of fixed policies, not policy learning. Using a bandit would add
confounders and require a different evaluation. The RAIL bandit is therefore
cited but not implemented.

## 10. Why was rOOD not implemented?

The testbed has no characterized LiDAR observation-shift baseline comparable to
RAIL. Implementing rOOD without such a baseline would create a metric without
valid calibration. The absence is declared; rCAN, rCURV and rTTC are retained.

## 11. Why not use the integrated index as the trigger?

The integrated index mixes cyber and physical evidence and is dominated by
legitimate physical proximity in some conditions. Using it as a trigger would
conflate physical scene geometry with intrusion. The response policy uses
specific indicators and explicit authority instead. The integrated index is
presented as complementary information.

## 12. How is the curvature reference obtained?

The monitor compares the IMU-observed curvature with a steering-based reference.
The operational path uses the nominal controller reference with a stability gate;
the privileged offline planner reference has zero authority. This distinction is
documented because a privileged reference would leak planning information.

## 13. How was ground-truth leakage avoided?

Ground truth is kept in separate `ground_truth.jsonl` files and used only for
retrospective evaluation and the interface’s labelled attack window. The IDS,
protocol validation and mitigation do not receive labels or future frames.
Offline risk evaluation uses causal prefixes.

## 14. Why are A1 and A2 shadow-only?

They model functional and resource availability, not physical actuation. Making
them command the vehicle would invent a physical consequence that the synthetic
ECU/session model does not support. Shadow-only keeps the claim proportional:
A1/A2 demonstrate logical availability and policy, not vehicle dynamics.

## 15. Why was the exploratory 50% not confirmed?

It came from three Phase 7 runs with a small denominator and high variance. The
10-block campaign produced 31.2% with a 95% CI of [23.5; 38.0]%. The exploratory
value is retained as history, not as the main estimate.

## 16. Are ten repetitions sufficient?

They are sufficient to estimate the observed campaign variability and produce
the reported block-bootstrap intervals, but not for definitive generalization or
a powered equivalence claim. No prior power analysis was performed. M05 and M06
have small denominators, so their relative reductions are unstable.

## 17. Can the mechanism be used in a real vehicle?

Not directly. It uses a virtual CAN bus, synthetic ECU/session models, a
privileged curvature reference and simulator sensors. A real deployment would
require a hardware root of trust, key lifecycle, real-time constraints, physical
CAN arbitration and vehicle-level safety validation.

## 18. Why did integrated defence not outperform authentication?

When authentication blocks the replay, the lateral shield has no malicious
trajectory to correct. M05−M03 is +0.026 m with a CI that includes zero. This is
absence of measurable physical benefit, not proof of equivalence; the design
does not test integration under authentication failure.

## 19. What are the main threats to validity?

CARLA non-determinism, 10 blocks, virtual CAN, synthetic ECU/sessions, privileged
offline curvature reference, IDS false positives, replay limited to steering,
no rOOD and no physical vehicle. Zero collisions is not a general safety proof.

## 20. What are the next scientific steps?

Physical CAN bench validation; hardware-backed authentication; multi-ID and
longitudinal replay; rOOD with a defensible LiDAR baseline; pre-registered power
analysis; longitudinal mitigation beyond shadow; cross-map/seed generalization;
and operator studies for graded authority.

## 21. Why preserve the original README and license?

The extension is additive. The original project is MIT-licensed and its authors
must remain credited. Replacing the original README would obscure provenance and
license obligations. The extension section is appended and the original text is
preserved.

## 22. What should not be claimed from this work?

Do not claim general vehicle safety from zero collisions; do not claim M05 is
equivalent to M03; do not call the lateral shield a replay blocker; do not call
rTTC an intrusion detector; do not present the exploratory 50% as the main
result; do not claim physical CAN fidelity.
