# Quick demo guide

Date: 25 November 2026
Release: `risk-aware-cybersecurity-v1.0`
Audience: live academic demonstration, no prior reading required.

## 1. Start

```bash
cd "/home/rescue/Área de trabalho/yes-carla-can"
.venv/bin/python reproduction/phase9/server.py
```

Open:

```text
http://127.0.0.1:8765
```

Check:

```bash
curl -s http://127.0.0.1:8765/api/health
```

Expected: `ok: true`, `runs: 168`, `phase8_official: 60`,
`carla_required: false`, `socketcan_required: false`.

No CARLA, `vcan0`, root or internet is needed. The server binds to loopback.

## 2. Recommended screen flow

| Step | Condition | Tick | Message |
|---|---|---:|---|
| 1 | M01 | 100 | legitimate operation; residual ~0.10 m is simulator noise |
| 2 | E03 | 100 | IDS detects replay but does not prevent it |
| 3 | E04 | 100 | authentication blocks the replay before actuation |
| 4 | M04 | 100 | risk-aware lateral mitigation contains, but does not block |
| 5 | E09 | 45 | access control keeps the synthetic ECU operational |
| 6 | E15 | 50 | session admission rejects Sybil requests, preserves legitimate slots |
| 7 | E17 | 28 | legitimate high demand creates policy rejections, not an attack |
| 8 | Results | — | 31.2% vs 95.5%; M05 and M06 boundaries |

Use `Demo sequence` for this exact order, or navigate manually by condition and
tick.

## 3. Three-minute version

**0:00–0:20 — Framing.**
“We compare detection, prevention and physical mitigation for three CAN attack
classes in a synthetic CARLA testbed. The question is not whether we can detect
everything, but what each layer actually prevents.”

**0:20–0:50 — M01.**
Show the legitimate trajectory and reference. Point out that M01 is not exactly
zero; the mean deviation is 0.10 m and reflects CARLA nondeterminism.

**0:50–1:25 — E03.**
Show the replay window, IDS alerts, and the diverging trajectory. “Detection is
working, but the malicious command is still applied. Precision is 0.24 and FPR
5.05% in this condition.”

**1:25–1:55 — E04.**
Show the rejection and the trajectory near the reference. “Authentication blocks
18/18 replays. This is prevention, not mitigation.”

**1:55–2:35 — M04.**
Show `LATERAL_PROTECTION`, alpha 0.8, 24 ticks. “The shield reduces deviation by
31.2%, or 1.006 m. It does not block the replay; it reduces the consequence.”

**2:35–3:00 — Results.**
“Protocol prevention dominates. Integrated mitigation does not improve on
authentication. Legitimate operation with mitigation has zero interventions.
These are bounded synthetic results.”

## 4. Five-minute version

Add two functional scenarios after M04:

**ECU (1 min).** Open E09 at tick 45. Show the state machine and the rejected
request. “The ECU stays `OPERATIONAL`; no braking loss is simulated. Authorized
maintenance E10 remains allowed.”

**Sessions (1 min).** Open E15 at tick 50. Show the six slots and the split
between authentication rejections and admitted legitimate sessions. Then open
E17 at tick 28. “Saturation can be legitimate; quota/capacity rejections are
policy outcomes.”

Finish with the results page and one limitation sentence.

## 5. Ten-minute version

Use the full sequence and add:

- M02 vs M04 comparison: show shared axes and the paired block contrast;
- M03 vs M05: show that integration adds no measured physical benefit;
- M06 vs M01: show zero interventions;
- risk panel: explain rCAN, rCURV, rTTC, rDEADLINE and coverage;
- provenance panel: show run ID, phase, block and hashes;
- `Scientific Results`: detection table, audit, Q1–Q5, limitations;
- final statement on validity.

Suggested timing:

| Segment | Time |
|---|---:|
| Problem, platform, taxonomy | 2 min |
| Replay M01/E03/E04/M04 | 3 min |
| ECU E09 | 1 min |
| Sessions E15/E17 | 1.5 min |
| Comparisons and results | 2 min |
| Limitations and close | 0.5 min |

## 6. Selected runs

The interface chooses the median official M01–M06 run by maximum deviation:

| Condition | Run ID | Block |
|---|---|---|
| M01 | `S03-M01-r107-20261125T200741Z-d8c8dd4d` | 7 |
| M02 | `S03-M02-r106-20261125T200616Z-d8c8dd4d` | 6 |
| M03 | `S03-M03-r109-20261125T200915Z-d8c8dd4d` | 9 |
| M04 | `S03-M04-r101-20261125T200243Z-d8c8dd4d` | 1 |
| M05 | `S03-M05-r107-20261125T200707Z-d8c8dd4d` | 7 |
| M06 | `S03-M06-r105-20261125T200542Z-d8c8dd4d` | 5 |

E03/E04/E09/E15/E17 use the first official run of each condition.

## 7. Recovery

| Problem | Action |
|---|---|
| modal open | `Close` |
| page blank | reload; check `api/health` |
| port busy | `--port 8766` |
| figures blank | reload once; open figure in new tab |
| risk series missing | explain that the condition did not record it |
| run not playable | select another official run |
| CARLA off | expected; do not start it |

## 8. Static alternative

If the live application cannot run:

1. show `screenshots/01_playback_replay_mitigation_1920.png`;
2. show `screenshots/03_playback_ecu_1920.png`;
3. show `screenshots/04_playback_sybil_1920.png`;
4. show `screenshots/06_strategy_comparison_1920.png`;
5. show `screenshots/07_scientific_results_1920.png`;
6. use `figures/fig1_deviation_distribution.png`,
   `figures/fig2_paired_m02_m04.png` and
   `figures/fig4_m04_commands_authority.png` for the quantitative story.

## 9. Closing sentence

“Protocol prevention is the strongest mechanism in this study; risk-aware
mitigation is partial containment; integrated mitigation does not add physical
benefit once authentication is present; and all claims are limited by the
synthetic testbed.”
