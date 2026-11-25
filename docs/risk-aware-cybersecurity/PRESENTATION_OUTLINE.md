# Presentation outline

Date: 25 November 2026
Target: 20–25 minute academic presentation
All figures and numbers are real project artifacts. No illustrative result is
presented as evidence.

## Slide 1 — Title

**Objective:** identify the project and its scope.
**Content:** title, author/institution, `risk-aware-cybersecurity-v1.0`, date,
“simulation-only, synthetic CAN”.
**Visual:** project name; optional
`screenshots/07_scientific_results_1920.png`.
**Message:** a reproducible cyber-physical security study built on an open
CARLA–CAN platform.
**Speech:** “This work extends Yes, CARLA CAN with three attack classes,
protocol defences, a risk monitor and a selective physical mitigation layer.”

## Slide 2 — Research problem

**Objective:** motivate the problem.
**Content:** CAN lacks native authentication/freshness; attacks can become
physical; detection alone does not prevent actuation.
**Visual:** simple pipeline CAN → validation → actuation, with attack injection
before validation.
**Message:** the central question is what each security layer actually prevents.
**Speech:** “We separate detection, prevention, risk and mitigation instead of
treating them as one score.”

## Slide 3 — Original Yes, CARLA CAN

**Objective:** credit and explain the base platform.
**Content:** CARLA 0.9.15, `vcan0`, DBC, modules, original attacks and temporal
IDS; MIT license.
**Visual:** original architecture image from the repository or text diagram.
**Message:** the baseline already integrates simulation and virtual CAN; our
extension adds controlled security experiments.
**Speech:** “The original platform is preserved; our changes are additive and
credited.”

## Slide 4 — Attack taxonomy

**Objective:** position the scenarios in the SoK.
**Content:** I4 replay, A1 ECU disabling, A2 Sybil exhaustion; DI4
authentication; DI2 implementation/patching.
**Visual:** table mapping attack → resource → defence.
**Message:** three distinct resources: command integrity, functional
availability, session availability.
**Speech:** “The taxonomy is descriptive, not a claim of protocol fidelity.”

## Slide 5 — Proposed architecture

**Objective:** show the experimental pipeline.
**Content:** producer → codec → transport → validation → risk → response →
shield → actuation → logging.
**Visual:** architecture diagram from the report.
**Message:** each layer is separable and independently testable.
**Speech:** “This separation is what allows us to attribute effects.”

## Slide 6 — Replay and authentication

**Objective:** explain C1.
**Content:** stale steering replay; freshness/HMAC gate; M02/M03/E03/E04.
**Visual:** `figures/fig2_paired_m02_m04.png`.
**Message:** authentication blocks before actuation; the IDS only observes.
**Speech:** “18/18 replays are blocked, and the protected trajectory stays near
the legitimate reference.”

## Slide 7 — ECU functionality and access control

**Objective:** explain C2.
**Content:** synthetic assistance ECU; deny-by-default diagnostic policy;
authentication vs authorization; E09/E10/E11.
**Visual:** `figures/fig7_a1_availability.png`.
**Message:** unauthorized disablement is rejected; maintenance remains
authorized; no physical braking consequence is simulated.
**Speech:** “A1 is a functional-availability experiment, shadow-only.”

## Slide 8 — Session exhaustion and resource protection

**Objective:** explain C3.
**Content:** six slots; authentication, quotas, TTL; E13/E14/E15/E17.
**Visual:** `figures/fig8_a2_resources.png`.
**Message:** admission control preserves legitimate service; saturation is not
automatically an attack.
**Speech:** “E17 is the negative control: legitimate high demand also creates
rejections, but they are policy outcomes.”

## Slide 9 — RAIL-inspired risk assessment

**Objective:** explain C4.
**Content:** rCAN, rDEADLINE, rCURV, rTTC; Noisy-OR; coverage; rOOD not
implemented.
**Visual:** `figures/fig11_indicators.png`.
**Message:** risk is multi-source; rTTC is physical, not an intrusion detector.
**Speech:** “We reuse the equations, not the learned RAIL stack.”

## Slide 10 — Risk-aware response and graded authority

**Objective:** explain C5.
**Content:** response states; lateral alpha; persistence; longitudinal shadow;
integrated index not a trigger.
**Visual:** `figures/fig4_m04_commands_authority.png`.
**Message:** mitigation is consequence reduction, not replay blocking.
**Speech:** “Alpha reaches 0.8; the shield is reactive and bounded.”

## Slide 11 — Experimental methodology

**Objective:** establish rigor.
**Content:** 10 randomized blocks; n=10; frozen protocol `4d9b44e`; reference
M01 mean; metric; block bootstrap 10,000, seed 20261125.
**Visual:** table of M01–M06 conditions and evidence classes.
**Message:** exploratory, functional and confirmatory evidence are not pooled.
**Speech:** “The estimate is the mean of per-block reductions, not a ratio of
means.”

## Slide 12 — Detection and prevention results

**Objective:** separate Q1 and Q2.
**Content:** E03 precision 0.24/FPR 5.05%; E14 0.75/0.53%; authentication
18/18; access control 18/18; admission 6/6.
**Visual:** `figures/fig9_ids_performance.png`.
**Message:** detection is useful but not sufficient; protocol defence is
decisive.
**Speech:** “The IDS detects events, but prevention removes the command.”

## Slide 13 — Physical mitigation results

**Objective:** present Q4.
**Content:** M01–M06 table; M04−M02 −1.006 m, 31.2%, CI [−1.265; −0.724].
**Visual:** `figures/fig1_deviation_distribution.png` and
`figures/fig3_trajectories.png`.
**Message:** mitigation is partial: 2.15 m residual against 0.10 m baseline.
**Speech:** “The confirmatory estimate is 31.2%, not the exploratory 50%.”

## Slide 14 — Integrated defence and legitimate operation

**Objective:** present Q5.
**Content:** M05−M03 +0.026 m [−0.055; +0.116]; M06−M01 +0.007 m; zero M06
interventions.
**Visual:** `figures/fig5_m03_vs_m05.png` and `figures/fig6_legit_interventions.png`.
**Message:** no additional physical benefit once authentication blocks; no
proof of equivalence.
**Speech:** “Absence of measurable gain is not equivalence, and zero
interventions is not a general safety proof.”

## Slide 15 — Interactive demonstration

**Objective:** show the artifact.
**Content:** playback, CAN/risk/authority synchronization, ECU state machine,
session slots, comparison, results.
**Visual:** `screenshots/01_playback_replay_mitigation_1920.png` and
`screenshots/04_playback_sybil_1920.png`.
**Message:** the interface replays recorded artifacts and labels recorded vs
computed vs unavailable.
**Speech:** “The demo runs without CARLA or vcan0 and never modifies logs.”

## Slide 16 — Limitations and conclusions

**Objective:** close with calibrated claims.
**Content:** non-determinism, 10 blocks, virtual CAN, synthetic ECU/sessions,
privileged reference, IDS FPs, no rOOD, no physical vehicle.
**Visual:** limitations table or contribution matrix
(`figures/fig12_contribution_matrix.png`).
**Message:** protocol prevention dominates; mitigation is partial containment;
results are bounded but reproducible.
**Speech:** “The project delivers a reproducible comparison and a clear
negative result about integrated mitigation, not a general safety guarantee.”

## Optional backup slides

- risk formulas and calibration;
- provenance and hashes;
- tests and reproducibility commands;
- Q1–Q5 detailed answers;
- demo recovery.
