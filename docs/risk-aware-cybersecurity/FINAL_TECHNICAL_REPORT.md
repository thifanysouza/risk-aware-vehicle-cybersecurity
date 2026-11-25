# Risk-Aware Cyber-Physical Security for an Extended CARLA–CAN Testbed

**Final technical report**
Project: Risk-Aware Cybersecurity in Yes, CARLA CAN
Date: 25 November 2026
Version: `risk-aware-cybersecurity-v1.0`
Code baseline: Yes, CARLA CAN (MIT); extension commits listed in §17.

---

## Abstract

This report presents the final consolidation of a risk-aware cyber-physical
security extension built on the open-source **Yes, CARLA CAN** platform. The
original platform couples the CARLA driving simulator to a virtual SocketCAN
bus and provides synthetic attacks and a temporal intrusion detector. This work
adds three experimentally separated adversarial scenarios derived from the SoK
taxonomy — replay (I4), ECU functionality disabling (A1) and Sybil exhaustion
(A2) — together with protocol-level defences, a cyber-physical risk monitor
inspired by RAIL, a selective lateral mitigation shield, graded authority and an
offline interactive demonstrator.

The evaluation contains 51 functional official runs, 21 exploratory runs and a
confirmatory campaign of 60 runs arranged in 10 randomized blocks. The primary
metric is the maximum lateral deviation from the legitimate M01 reference
trajectory. Authentication reduces the replay deviation by 95.5% relative to
the unprotected replay condition (absolute difference −3.011 m). Risk-aware
lateral mitigation reduces it by 31.2% (−1.006 m, 95% CI [−1.265; −0.724] m).
The earlier exploratory estimate of 50% was not confirmed. Integrated mitigation
does not improve on authentication (+0.026 m for M05−M03), and legitimate
operation with mitigation receives no physical intervention (+0.007 m for
M06−M01). The results support a clear conclusion: protocol prevention dominates;
risk-aware mitigation is partial containment, not a replay blocker. All results
are bounded by the simulator, the virtual bus and a synthetic ECU/session model.

**Keywords:** automotive cybersecurity; CAN; replay; ECU disabling; Sybil
exhaustion; risk-aware response; CARLA; reproducibility.

## 1. Introduction

Modern vehicles expose a large attack surface through in-vehicle networks.
The Controller Area Network (CAN) remains widely deployed because it is simple,
deterministic and inexpensive, but it lacks native authentication, freshness and
identity. Security research has produced a broad set of attacks and defences;
the SoK by Serag et al. systematizes this space and highlights that many
security problems are not exclusive to CAN [S1].

Experimental platforms often isolate one layer: a simulator, a CAN bus, an IDS
or an attack script. **Yes, CARLA CAN** integrates these layers in a reproducible
testbed with a virtual CAN interface, a DBC schema, CARLA sensors, synthetic
attacks and a temporal IDS [T1]. The present work asks whether that platform can
support a scientifically controlled comparison of detection, prevention, risk
assessment and physical mitigation across three representative attack classes.

The contribution is not a new attack family. It is an experimental architecture
and evaluation that connects protocol-level defences, cyber-physical risk and
graded response, while keeping the scientific claims proportional to the
evidence.

## 2. Research problem

The project addresses four coupled questions:

1. Can a temporal IDS detect the selected attacks without unacceptable false
   positives?
2. Can protocol-level mechanisms prevent the attacks before actuation?
3. Can a causal cyber-physical monitor distinguish an attempted attack from a
   consequential physical outcome?
4. When prevention is absent, can risk-aware lateral mitigation reduce the
   physical consequence without affecting legitimate operation?

A fifth question concerns complementarity: does an integrated defence add
benefit once a specific protocol defence is already present?

## 3. Objectives

- Preserve and correct the original Yes, CARLA CAN baseline without changing its
  scientific identity.
- Implement bounded, reproducible models of replay (I4), ECU disabling (A1) and
  Sybil exhaustion (A2).
- Separate detection, prevention, risk assessment and mitigation experimentally.
- Evaluate protocol defences against unprotected and legitimate baselines.
- Adapt the RAIL risk index without importing the RAIL stack or its learned
  components.
- Implement selective lateral mitigation with graded authority, keeping
  longitudinal protection in shadow.
- Run a confirmatory block-randomized campaign and report uncertainty.
- Provide an offline demonstrator and complete reproducibility materials.

## 4. Background and related work

### 4.1 CAN security taxonomy

The SoK v5 classifies replay as **I4 — Impersonation & Replay**, ECU
functionality disabling as **A1**, and Sybil exhaustion as **A2** [S1]. Reference
defences include **DI2 — Patching & Implementation** and **DI4 — Message
Authentication**. This project uses those categories as the external vocabulary,
but implements bounded synthetic models rather than claiming fidelity to a
specific vehicle or protocol stack.

### 4.2 RAIL

RAIL proposes an interpretable Intrusion Risk Index (IRI) that fuses curvature
integrity, time-to-collision and observation-shift consistency through a
weighted Noisy-OR, followed by shield selection and graded authority blending
[S2]. This work reuses the equations and the separation between risk and
authority, but not the contextual bandit, reinforcement learning, replay buffer
or LiDAR-based rOOD. Those omissions are deliberate scope decisions, not
unreported failures.

### 4.3 CARLA and Yes, CARLA CAN

CARLA provides an open urban driving simulator with synchronized sensors and a
Python API [S3]. Yes, CARLA CAN adds a virtual CAN bus (`vcan0`), a DBC schema,
keyboard-to-CAN control, synthetic attacks and a temporal IDS [T1]. The original
platform is MIT-licensed and remains credited throughout.

## 5. Original Yes, CARLA CAN architecture

The original platform comprises:

- a CARLA server and Python client that spawn the ego vehicle and sensors;
- a virtual SocketCAN interface (`vcan0`);
- a DBC file defining throttle, brake, steer, gear and body messages;
- a vehicle-control module that publishes driver input as CAN frames;
- a cyberattack module for spoofing and denial of service;
- a temporal IDS that flags inter-arrival deviations;
- a GUI and a small unit-test suite.

Its main limitation for this project is that attacks, detection and physical
consequence are not separated into controlled experimental conditions. The
extension addresses that gap while preserving the original modules and licence.

## 6. Proposed extensions

The extension is organized into six contributions:

| ID | Contribution | Main mechanism |
|---|---|---|
| C1 | Replay and authentication | bounded stale steering replay; freshness/HMAC gate |
| C2 | ECU disabling and access control | synthetic assistance ECU; deny-by-default diagnostic policy |
| C3 | Sybil exhaustion and sessions | six-slot session manager; authentication, quotas, TTL |
| C4 | Cyber-physical risk | rCAN, rDEADLINE, rCURV, rTTC; Noisy-OR indices |
| C5 | Selective mitigation | risk-triggered lateral shield; graded authority |
| C6 | Infrastructure and demonstrator | synchronized logging, campaign, analysis, offline UI |

The implementation remains Python 3.9 and uses the existing virtual CAN. The
demonstrator is a separate read-only web application and is not part of the
control loop.

## 7. Threat models

### 7.1 Replay (I4)

An adversary records legitimate steering frames and replays them with stale
counters. The bounded model replays six frames per run into the steering
channel. The attack is effective when a stale command is accepted and the
vehicle deviates from the legitimate reference. It does not model a full
vehicle protocol stack or arbitrary CAN IDs.

### 7.2 ECU functionality disabling (A1)

An unauthenticated diagnostic request attempts to force a synthetic assistance
ECU into `UNAVAILABLE`. The model separates authentication from authorization:
a valid credential without permission is still rejected. The ECU is shadow-only
and does not command braking or steering; no physical loss of braking is
simulated.

### 7.3 Sybil exhaustion (A2)

Multiple synthetic identities request sessions from a six-slot manager. The
attack succeeds functionally if unauthenticated identities occupy capacity and
legitimate clients are denied. The manager separates authentication failures,
quota violations and capacity exhaustion. Saturation alone is not labelled an
attack.

## 8. Attack and defence scenarios

| Scenario | Conditions | Attack | Defence | Primary outcome |
|---|---|---|---|---|
| S03 replay | M01–M06; E01–E05 | stale steering replay | IDS, authentication, risk mitigation | lateral deviation |
| S04 A1 | E06–E12 | unauthorized disable | access control, authorization | functional availability |
| S05 A2 | E13–E17 | Sybil session requests | admission, quota, TTL | legitimate service |
| S06 following | 3 exploratory runs | none | longitudinal shadow | TTC/gap safety |

The confirmatory campaign uses M01–M06:

- M01 legitimate baseline;
- M02 replay with temporal IDS;
- M03 replay with authentication;
- M04 replay with risk-aware lateral mitigation;
- M05 authentication plus risk mitigation;
- M06 legitimate operation with risk mitigation.

## 9. Cyber-physical risk assessment

The monitor computes four indicators:

| Indicator | Source | Interpretation |
|---|---|---|
| rCAN | IDS, structural and authentication evidence | observable CAN anomaly |
| rDEADLINE | accepted periodic messages | staleness risk |
| rCURV | IMU yaw rate and steering reference | actuation inconsistency |
| rTTC | radar range and closing speed | physical proximity |

The cyber index combines rCAN and rDEADLINE; the physical index combines rCURV
and rTTC; the integrated index combines both families with Noisy-OR. Missing
values are omitted with explicit coverage and are never replaced by zero.

The monitor is causal in the offline evaluation and uses only information
available at the tick. The curvature reference is an explicit experimental
input. In the operational path it is the nominal controller reference; the
privileged offline reference carries zero authority.

![Risk indicators across conditions](figures/fig11_indicators.png)

**Figure 1.** Recorded risk indicators. rTTC is elevated during legitimate
proximity; it is not an intrusion detector.

## 10. Risk-aware mitigation

The lateral shield blends the nominal steering command with a protected command
using a graded authority `α_lateral`. The response manager selects among
`NOMINAL`, `CYBER_ALERT`, `AVAILABILITY_RESPONSE`, `LATERAL_PROTECTION`,
`LONGITUDINAL_PROTECTION` and `FAIL_SAFE`. Lateral authority is bounded at 0.8.
Longitudinal protection remains shadow-only.

The policy uses persistence and hysteresis to avoid oscillation. It does not
use the integrated index as a trigger. The shield is reactive: it reduces the
physical consequence of an accepted malicious command; it does not block the
replay at the protocol layer.

## 11. Experimental methodology

### 11.1 Design

The confirmatory campaign contains 10 blocks. Each block runs M01–M06 in a
randomized, reproducible order with a recorded seed. The protocol and code were
frozen at commit `4d9b44e` before execution. The mitigation code is `2f669da`.

### 11.2 Metric

The primary metric is the maximum lateral deviation, in metres, between the
recorded CARLA position and the legitimate reference trajectory aligned by tick.
The reference is the mean of the 10 official M01 runs in the same campaign. It
is an offline evaluation reference, never an operational input.

### 11.3 Statistics

The unit is the independent run (n=10 per condition). Pairwise contrasts are
computed per block for:

- M04−M02 (risk mitigation vs unprotected replay);
- M03−M02 (authentication vs unprotected replay);
- M05−M03 (integrated vs authentication);
- M06−M01 (legitimate with mitigation vs baseline).

Confidence intervals use a block-preserving bootstrap with 10,000 resamples and
seed `20261125`. Relative reduction is the **mean of per-block relative
reductions**, not the ratio of means. No prior power analysis was performed.

### 11.4 Evidence classes

Functional runs (51) evaluate mechanisms. Exploratory runs (21) generated the
initial 50% hypothesis. Confirmatory runs (60) test the physical mitigation
claim. They are not pooled.

## 12. Results

### 12.1 Condition summary

| Condition | n | Max deviation (m) | Median | Final yaw (°) | Lateral ticks |
|---|---:|---:|---:|---:|---:|
| M01 | 10 | 0.10 ± 0.06 | 0.07 | −2.58 ± 0.33 | 0 |
| M02 | 10 | 3.16 ± 0.38 | 3.22 | 18.77 ± 2.35 | 0 |
| M03 | 10 | 0.15 ± 0.12 | 0.07 | −2.24 ± 0.73 | 0 |
| M04 | 10 | 2.15 ± 0.34 | 2.11 | 10.39 ± 2.03 | 24/run |
| M05 | 10 | 0.17 ± 0.12 | 0.15 | −2.36 ± 0.76 | 0 |
| M06 | 10 | 0.11 ± 0.07 | 0.07 | −2.41 ± 0.49 | 0 |

No collision, lane invasion or fail-safe occurred in the 60 runs.

![Distribution of maximum lateral deviation](figures/fig1_deviation_distribution.png)

**Figure 2.** Distribution of the primary metric by condition (n=10).

### 12.2 Contrasts

| Contrast | Absolute (m) | 95% CI (m) | Relative | 95% CI |
|---|---:|---|---:|---|
| M04−M02 | −1.006 | [−1.265; −0.724] | 31.2% | [23.5; 38.0] |
| M03−M02 | −3.011 | [−3.212; −2.797] | 95.5% | [93.3; 97.3] |
| M05−M03 | +0.026 | [−0.055; +0.116] | unstable | — |
| M06−M01 | +0.007 | [−0.050; +0.063] | unstable | — |

![Paired M02–M04 comparison](figures/fig2_paired_m02_m04.png)

**Figure 3.** Paired M02–M04 differences by block.

### 12.3 Detection

| Condition | TP | FP | FN | Precision | Recall | FPR |
|---|---:|---:|---:|---:|---:|---:|
| E03 | 6 | 19 | 0 | 0.24 | 1.00 | 5.05% |
| E08 | 1 | 0 | 0 | 1.00 | 1.00 | 0.00% |
| E14 | 6 | 2 | 0 | 0.75 | 1.00 | 0.53% |

The IDS detects the observable events but is not intent-specific. E08 has only
one positive event and does not establish general precision.

### 12.4 Prevention and availability

- authentication: 18/18 replays blocked; 376/376 legitimate frames accepted in
  the protected legitimate condition;
- access control: 18/18 unauthorized A1 requests rejected; 4/4 authorized
  maintenance operations preserved;
- session admission: 6/6 Sybil sessions rejected; 2/2 legitimate sessions
  admitted; zero false blocks in the protected legitimate condition;
- E17: 8/12 legitimate high-demand requests served; quota/capacity rejections
  are policy outcomes, not attack evidence.

### 12.5 Physical mitigation

M04 uses 24 lateral protection ticks per run on average, reaches `α_lateral=0.8`,
and first activates around 4.85 s. It reduces the deviation from 3.16 m to
2.15 m. The residual is still far from the 0.10 m legitimate baseline.

![M04 commands and authority](figures/fig4_m04_commands_authority.png)

**Figure 4.** M04 intended, received and applied commands with graded lateral
authority.

### 12.6 A1 and A2 visual outcomes

![A1 functional availability](figures/fig7_a1_availability.png)

**Figure 5.** Synthetic ECU availability. E07/E08 show unauthorized
unavailability; E09 remains operational.

![A2 resource availability](figures/fig8_a2_resources.png)

**Figure 6.** Session resource occupancy. E15 preserves legitimate service;
E17 shows legitimate high demand with policy rejections.

## 13. Discussion

Three findings dominate.

First, **prevention beats mitigation**. Authentication removes the replay before
it can affect the physical trajectory, with a 95.5% reduction. The lateral shield
is useful only when prevention is absent, and it leaves a substantial residual.

Second, **risk is not a binary detector**. rCAN and rCURV separate attempted
from consequential replay, but the IDS contributes false positives and the
curvature reference is privileged. rTTC is physical and should not be presented
as intrusion evidence.

Third, **integration has a boundary condition**. When authentication already
blocks the replay, adding mitigation has no physical consequence to reduce. This
is an absence of measurable benefit, not proof of equivalence.

The system is best characterized as a **defence-in-depth experimental
architecture**: protocol mechanisms protect correctness and availability;
risk-aware mitigation provides partial containment when correctness is already
lost.

## 14. Threats to validity

- **Internal:** CARLA is not deterministic; sensor noise and physics vary
  between runs. Blocking and M01 reference reduce but do not remove this.
- **Construct:** maximum lateral deviation captures trajectory consequence, not
  every safety property. Zero collisions is not a safety proof.
- **External:** `vcan0` is virtual; there is no physical arbitration, bitrate or
  ECU timing. The ECU and session manager are synthetic.
- **Statistical:** 10 blocks support the observed contrasts but not definitive
  generalization. No prior power analysis was performed.
- **Reference:** the curvature reference is privileged offline; operational
  authority is zero. The M01 reference is offline.
- **Detection:** the IDS has false positives and the service-channel alerts are
  not intent-specific.
- **Scope:** replay is limited to steering; A1/A2 are shadow-only; rOOD is not
  implemented; longitudinal protection is shadow-only.

## 15. Interactive demonstrator

The demonstrator is an offline local web application. It reads recorded JSONL
artifacts and never opens CARLA or SocketCAN. It provides:

- **Experiment Playback** for replay, ECU and Sybil conditions;
- **Strategy Comparison** with shared axes and a common simulated-time control;
- **Scientific Results** with conditions, contrasts, detection, provenance,
  Q1–Q5 and limitations;
- a guided eight-step presentation sequence;
- explicit labels for recorded, computed, unavailable, shadow and executed.

It indexes 168 artifacts, of which 167 are replayable; one preserved smoke
without `vehicle_state` is marked non-replayable. The interface binds to
`127.0.0.1` by default.

Start:

```bash
.venv/bin/python reproduction/phase9/server.py
# http://127.0.0.1:8765
```

## 16. Reproducibility

Environment: Linux, Python 3.9.25, CARLA 0.9.15, virtual SocketCAN, DMD DBC.
The offline analysis and demonstrator require no CARLA.

```bash
.venv/bin/python -m unittest discover -v
```

Result: 189 tests, 189 PASS. Browser self-test: 19/19 PASS.

The confirmatory analysis can be regenerated from the recorded artifacts:

```bash
.venv/bin/python reproduction/phase8/analyze.py \
  --results /mnt/yes-carla/risk-aware-cybersecurity/results
```

Figures:

```bash
.venv/bin/python reproduction/phase8/figures.py \
  --results /mnt/yes-carla/risk-aware-cybersecurity/results
```

The complete commands, data layout and teardown are in
`REPRODUCIBILITY_GUIDE.md`.

## 17. Conclusions

The project delivered a controlled comparison of detection, prevention, risk
assessment and mitigation over three SoK-derived attack classes. The main
results are:

- authentication blocks replay and reduces deviation by 95.5%;
- risk-aware lateral mitigation reduces deviation by 31.2% (1.006 m), a partial
  containment;
- integrated mitigation adds no measured physical benefit over authentication;
- legitimate operation with mitigation receives no physical intervention;
- the IDS detects observable events but has limited precision;
- the risk monitor separates attempted from consequential replay, while rTTC
  remains physical and rDEADLINE was not exercised.

The confirmatory campaign supersedes the exploratory 50% estimate. The project
does not claim general vehicle safety, physical CAN fidelity or equivalence
between M05 and M03.

Reference commits: baseline `f14678d`; protocol/campaign `4d9b44e`; mitigation
`2f669da`; final report and release tag recorded in `PROGRESS_LOG.md`.

## 18. Future work

- Validate the architecture on a physical CAN bench with proper arbitration.
- Add a hardware root of trust and a realistic key lifecycle.
- Extend replay beyond steering and include multi-ID coordinated attacks.
- Characterize LiDAR and implement rOOD with a defensible baseline.
- Evaluate adaptive risk thresholds with pre-registered power analysis.
- Test longitudinal mitigation beyond shadow mode in a controlled setting.
- Evaluate generalization across maps, seeds and CARLA versions.
- Study operator interaction and explainability of graded authority.

## 19. References

[S1] K. Serag et al., “SoK: Kicking CAN Down the Road. Systematizing CAN
Security Knowledge,” arXiv:2510.02960v5, 2026; to appear NDSS 2027.

[S2] D. Wasif et al., “RAIL: Risk-Aware Human-in-the-Loop Framework with
Adaptive Intrusion Response for Autonomous Vehicles,” VehicleSec 26, 2026,
pp. 371–388.

[S3] A. Dosovitskiy et al., “CARLA: An Open Urban Driving Simulator,” CoRL
2017, PMLR 78, pp. 1–16.

[T1] L. Luz, “Yes, CARLA CAN,” GitHub, MIT, 2026.

Full entries: `REFERENCES.md` and `references.bib`.
