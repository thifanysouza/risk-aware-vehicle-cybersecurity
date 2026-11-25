# Artifact index

Date: 25 November 2026
Release: `risk-aware-cybersecurity-v1.0`

Large experimental data remain on the HDD and are not duplicated in Git. Paths
marked **HDD** are under `/mnt/yes-carla/risk-aware-cybersecurity/`.

## 1. Essential artifacts

| Artifact | Path | Role |
|---|---|---|
| Final report | `docs/risk-aware-cybersecurity/FINAL_TECHNICAL_REPORT.md` | complete scientific narrative |
| Phase 10 closure | `docs/risk-aware-cybersecurity/PHASE_10_REPORT.md` | phase status and delivery |
| Consolidated analysis | HDD `results/phase8/analysis.json` | authoritative metrics/contrasts |
| Campaign manifest | HDD `results/phase8/campaign_manifest.json` | block/order/seed/run mapping |
| Provenance | HDD `results/phase8/PROVENANCE.json` | hashes of analysis, figures and code |
| Provenance audit | HDD `results/phase8/provenance/provenance_audit.json` | Phases 3–7 audit |
| Demonstrator | `reproduction/phase9/` | offline UI |
| Test suite | `tests/` | 189 Python tests |
| Quick demo | `docs/risk-aware-cybersecurity/QUICK_DEMO_GUIDE.md` | presentation entry point |
| Portable package | HDD `delivery/risk-aware-cybersecurity-demo-v1.0/` | minimal demo copy |

## 2. Code

| Area | Path | Classification |
|---|---|---|
| Original Yes, CARLA CAN modules | `CARLA_client_module.py`, `vehicle_controls_module.py`, `cyberattacks_module.py`, `intrusion_detection_module.py`, `attacks/`, `defense/`, `gui/`, `sensors/`, `can_network/` | original |
| Baseline corrections | `experimental/clock.py`, `config.py`, `events.py`, `logger.py`, `provenance.py`, `scenarios.py`, `serializers.py` | corrected/own |
| Replay/authentication | `experimental/replay.py`, `authentication.py`, `control.py` | own |
| ECU/access | `experimental/ecu.py`, `diagnostic.py`, `diagnostic_gateway.py`, `access_control.py` | own |
| Sessions | `experimental/sessions.py`, `session_gateway.py` | own |
| Risk | `experimental/risk/` | own, RAIL-adapted |
| Mitigation | `experimental/mitigation/` | own, RAIL-adapted |
| Phase analyses | `reproduction/phase1/` … `phase8/` | own |
| Demonstrator | `reproduction/phase9/` | own |
| Packaging | HDD `delivery/` | generated |

## 3. Configurations

| Artifact | Path | Notes |
|---|---|---|
| S03 configuration | HDD `results/phase8/protocol/` and `configs/` | frozen pre-campaign |
| DBC | `data/carla.dbc` | CAN schema |
| Risk calibration | HDD `results/phase6/calibration.json` | legitimate-only calibration |
| IDS baseline | HDD `results/phase2/` | original calibration |
| Phase 8 protocol | HDD `results/phase8/protocol/EVALUATION_PROTOCOL.md` | frozen protocol |
| Run manifests | HDD `results/phase8/runs/*/manifest.json` | code/config/seed per run |

## 4. Tests

| File | Coverage |
|---|---|
| `tests/test_baseline_characterization.py` | original baseline behaviour |
| `tests/test_experimental_infrastructure.py` | clock, config, events, logging, provenance |
| `tests/test_replay_authentication.py` | replay, freshness, HMAC, gate |
| `tests/test_ecu_diagnostic.py` | ECU state machine, diagnostic access |
| `tests/test_session_manager.py` | capacity, quota, TTL, admission |
| `tests/test_risk_monitor.py` | indicators, aggregation, causality |
| `tests/test_deadline_fixtures.py` | rDEADLINE fixtures |
| `tests/test_mitigation.py` | policy, authority, shields, safety |
| `tests/test_phase8_stats.py` | reduction, pairing, bootstrap, aggregation |
| `tests/test_phase9_demonstrator.py` | loading, sync, provenance, offline start, browser self-test |

Total: 189 tests + 19 JavaScript self-tests.

## 5. Documentation

| Document | Content |
|---|---|
| `PROJECT_MASTER_GUIDE.md` | master guide and state |
| `PROJECT_CONTEXT.md` | decisions and scope |
| `ROADMAP.md` | phases and gates |
| `PROGRESS_LOG.md` | dated activity log |
| `FINAL_TECHNICAL_REPORT.md` | English technical report |
| `PHASE_10_REPORT.md` | final closure |
| `PROJECT_FINAL_REPORT.md` | executive delivery report |
| `SCIENTIFIC_CONSOLIDATION.md` | Q1–Q5 |
| `CONTRIBUTION_TRACEABILITY.md` | C1–C6 |
| `FINAL_AUDIT.md` | audit and discrepancy resolution |
| `REPRODUCIBILITY_GUIDE.md` | commands and environment |
| `REFERENCES.md` / `references.bib` | bibliography |
| `QUICK_DEMO_GUIDE.md` | 3/5/10-minute demo |
| `PRESENTATION_OUTLINE.md` | 16-slide structure |
| `DEFENSE_QA.md` | anticipated questions |
| Phase reports 0–9 | detailed evidence |

## 6. Logs and manifests

| Artifact | Path | Retention |
|---|---|---|
| Phase 8 campaign log | HDD `results/phase8/logs/campaign-*.log` | retain |
| Per-run manifests | HDD `results/phase8/runs/*/manifest.json` | retain |
| Per-run summaries | HDD `results/phase8/runs/*/summary.json` | retain |
| Event logs | HDD `results/phase8/runs/*/events.jsonl` | retain |
| Ground truth | HDD `results/phase8/runs/*/ground_truth.jsonl` | retain, retrospective only |
| Sensor logs | HDD `results/phase8/runs/*/sensors/` | retain |
| Phase 3–7 logs | HDD `results/phase3` … `phase7` | retain |

## 7. Results and tables

| Artifact | Path |
|---|---|
| Condition summary | HDD `results/phase8/condition_summary.csv` |
| Primary contrasts | HDD `results/phase8/primary_contrasts.csv` |
| Run metrics | HDD `results/phase8/run_metrics.csv` |
| Analysis CSV | HDD `results/phase8/analysis.csv` |
| Tables | HDD `results/phase8/tables/` |
| Risk analysis | HDD `results/phase6/analysis.json` |
| Mitigation analysis | HDD `results/phase7/analysis.json` |
| Phase 8 analysis | HDD `results/phase8/analysis.json` |

## 8. Figures

| Figure | Path |
|---|---|
| 12 PNG + 12 PDF | HDD `results/phase8/figures/` |
| Figure index | HDD `results/phase8/figures/FIGURE_INDEX.md` |
| Report copies (9 PNG) | `docs/risk-aware-cybersecurity/figures/` |

## 9. Demonstrator captures

`docs/risk-aware-cybersecurity/screenshots/`:

- `01_playback_replay_mitigation_1920.png`
- `02_playback_replay_ids_1920.png`
- `03_playback_ecu_1920.png`
- `04_playback_sybil_1920.png`
- `05_playback_sybil_high_demand_1920.png`
- `06_strategy_comparison_1920.png`
- `07_scientific_results_1920.png`
- `08_playback_1366x768.png`
- `09_guided_demo_1920.png`

## 10. Presentation materials

| Material | Path |
|---|---|
| Slide outline | `docs/risk-aware-cybersecurity/PRESENTATION_OUTLINE.md` |
| Quick demo | `docs/risk-aware-cybersecurity/QUICK_DEMO_GUIDE.md` |
| Defense Q&A | `docs/risk-aware-cybersecurity/DEFENSE_QA.md` |
| Full demo guide | `docs/risk-aware-cybersecurity/DEMO_SCRIPT.md` |
| User guide | `docs/risk-aware-cybersecurity/DEMONSTRATOR_USER_GUIDE.md` |

No slide deck binary is generated; the outline maps each slide to real figures
and tables.

## 11. Portable package

Location:

```text
/mnt/yes-carla/risk-aware-cybersecurity/delivery/risk-aware-cybersecurity-demo-v1.0/
```

Contents: demonstrator code, selected runs, 10 M01 reference runs, phase 6 risk
for selected E runs, figures, screenshots, quick guide, manifests and
`SHA256SUMS`. Excludes CARLA, `.venv`, full datasets, caches and credentials.

Validation: run from package root with
`python3 reproduction/phase9/server.py --results results --port 8770`; check
`/api/health` and `sha256sum -c SHA256SUMS`.

## 12. Backups and preservation

- No backup copy of the full dataset is created; the authoritative copy is the
  HDD results tree.
- Original Git history is preserved.
- Pre-existing local modifications (`.gitignore`, environment scripts,
  `reproduction/environment/`) remain uncommitted and untouched.
- The release tag is local only; no remote or GitHub release exists.

## 13. What is essential vs optional

**Essential to reproduce results:** code, configurations, tests, phase 8
campaign manifest, run logs, analysis scripts, consolidated tables and figures.

**Optional for presentation:** screenshots, duplicate figure copies in `docs/`,
portable demo package.

**Not included:** CARLA binary, virtual environment, full 168-run dataset in Git,
caches, personal files, credentials.
