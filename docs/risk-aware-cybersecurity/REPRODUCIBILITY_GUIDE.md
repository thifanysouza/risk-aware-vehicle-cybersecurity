# Reproducibility guide

Date: 25 November 2026
Release: `risk-aware-cybersecurity-v1.0`
Scope: how to verify, regenerate and demonstrate the recorded results without
repeating the scientific campaign.

## 1. Requirements

### Mandatory for offline verification

- Linux (the original project was validated on Debian/Ubuntu; this work used
  Linux);
- Python 3.9.25 in `.venv`;
- read access to the recorded artifacts;
- a modern browser for the demonstrator.

### Only for replaying the simulator campaign

- CARLA 0.9.15 server and Python client;
- Linux `vcan` kernel module and `can-utils`;
- permission to create `vcan0` (normally `sudo`);
- CARLA-compatible GPU/driver.

Do **not** run a new campaign to verify this release. The official artifacts are
already recorded and hashed. CARLA was not started in Phase 10.

## 2. Versions

| Component | Version |
|---|---|
| OS | Linux (project environment) |
| Python | 3.9.25 |
| CARLA | 0.9.15 |
| cantools | 40.7.1 |
| python-can | 4.6.1 |
| NumPy | 2.0.2 |
| Matplotlib | 3.9.2 |
| pygame | 2.6.1 |
| PyYAML | 6.0.2 |
| jsonschema | 4.23.0 |
| can-utils | system package (virtual CAN) |
| Browser | Chrome/Chromium or Firefox |

The full dependency snapshot is in
`results/phase8/provenance/provenance_audit.json`.

## 3. Environment

The project environment is `.venv`:

```bash
cd "/home/rescue/Área de trabalho/yes-carla-can"
.venv/bin/python --version
# Python 3.9.25
```

Do not use the system Python 3.12 if it lacks the CARLA module. The offline
analysis and the demonstrator only need the standard library plus the analysis
dependencies already installed in `.venv`.

The setup scripts `0_install_dependencies.sh`, `1_up_environment.sh` and
`2_down_environment.sh` belong to the original project and may require `sudo`
and network access. They were not executed in Phase 10. Pre-existing local
modifications to the up/down scripts are preserved and are not part of this
release.

## 4. Data layout

Recorded artifacts live outside the Git tree on the HDD:

```text
/mnt/yes-carla/risk-aware-cybersecurity/results/
├── phase1-20261124/
├── phase2/
├── phase3/          # E01–E05, replay
├── phase4/          # E06–E12, A1
├── phase5/          # E13–E17, A2
├── phase6/          # risk monitor, calibration, offline analysis
├── phase7/          # exploratory M01–M06 + S06
└── phase8/          # confirmatory campaign, analysis, figures, provenance
    ├── analysis.json
    ├── campaign_manifest.json
    ├── condition_summary.csv
    ├── primary_contrasts.csv
    ├── run_metrics.csv
    ├── figures/
    ├── provenance/
    ├── runs/
    └── PROVENANCE.json
```

Each run directory contains `manifest.json`, `summary.json`, `events.jsonl`,
`ground_truth.jsonl` and sensor/state records.

## 5. Integrity checks

```bash
cd "/home/rescue/Área de trabalho/yes-carla-can"
.venv/bin/python - <<'PY'
import hashlib, json, pathlib
base = pathlib.Path('/mnt/yes-carla/risk-aware-cybersecurity/results/phase8')
prov = json.load(open(base / 'PROVENANCE.json'))
for key, name in {
    'analysis_json_sha256': 'analysis.json',
    'analysis_csv_sha256': 'analysis.csv',
    'campaign_manifest_sha256': 'campaign_manifest.json',
    'condition_summary_sha256': 'condition_summary.csv',
    'primary_contrasts_sha256': 'primary_contrasts.csv',
    'run_metrics_sha256': 'run_metrics.csv',
}.items():
    actual = hashlib.sha256((base / name).read_bytes()).hexdigest()
    print(name, actual == prov[key], actual)
PY
```

Expected: all entries print `True`.

## 6. Tests

Fully offline:

```bash
.venv/bin/python -m unittest discover -v
```

Expected: **189 tests, 189 PASS, 0 FAIL, 0 SKIP**.

Browser clock self-test:

```bash
# with the demonstrator running
google-chrome --headless=new --disable-gpu --no-sandbox \
  --virtual-time-budget=4000 --dump-dom \
  http://127.0.0.1:8765/selftest.html | grep SUMMARY
```

Expected: `SUMMARY 19/19 PASS`.

## 7. Regenerate metrics and figures

The official analysis is read-only input. Regenerate into a temporary directory,
never over the official files:

```bash
mkdir -p /tmp/ra10-analysis
.venv/bin/python reproduction/phase8/analyze.py \
  --output /tmp/ra10-analysis

mkdir -p /tmp/ra10-figures
.venv/bin/python reproduction/phase8/figures.py \
  --output /tmp/ra10-figures
```

`analyze.py` reads `results/phase8/campaign_manifest.json` and the run
directories, then writes metrics/tables/analysis into the chosen output. The
operation is deterministic given the recorded logs and the fixed bootstrap seed
`20261125`.

Do not run `reproduction/phase8/run_campaign.py` for verification: it would
execute a new campaign and overwrite/append experimental output. It is retained
for provenance and is not part of offline reproduction.

## 8. Offline demonstrator

```bash
.venv/bin/python reproduction/phase9/server.py
# http://127.0.0.1:8765
```

Alternative results directory:

```bash
.venv/bin/python reproduction/phase9/server.py \
  --results /path/to/results --port 8766
```

The server binds to `127.0.0.1` by default. Do not expose it to a public
network.

Health check:

```bash
curl -s http://127.0.0.1:8765/api/health
```

Expected: `ok: true`, `carla_required: false`, `socketcan_required: false`,
`runs: 168`, `phase8_official: 60`.

## 9. Portable demo package

The package is at:

```text
/mnt/yes-carla/risk-aware-cybersecurity/delivery/risk-aware-cybersecurity-demo-v1.0/
```

Run from the package root so relative run paths resolve:

```bash
cd /mnt/yes-carla/risk-aware-cybersecurity/delivery/risk-aware-cybersecurity-demo-v1.0
python3 reproduction/phase9/server.py --results results --port 8770
```

It contains selected replay, ECU and Sybil runs, the 10 M01 reference runs,
consolidated figures, screenshots, quick guide and checksums. It does not contain
CARLA, a virtual environment or the full 168-run dataset.

Validate checksums:

```bash
sha256sum -c SHA256SUMS
```

## 10. CARLA campaign reproduction (not executed in Phase 10)

Only if a new campaign is explicitly approved:

```bash
# 1. create/verify vcan0 (requires privileges)
sudo modprobe vcan
sudo ip link add dev vcan0 type vcan 2>/dev/null || true
sudo ip link set up vcan0

# 2. start CARLA 0.9.15 and the original environment
./1_up_environment.sh

# 3. run the blocked campaign
.venv/bin/python reproduction/phase8/run_campaign.py \
  --blocks 10 --interface vcan0 --port 2000

# 4. teardown
./2_down_environment.sh
```

These commands are documented for completeness, not as a request to run them.
A new campaign would produce new evidence and must not be merged with the
official release.

## 11. Teardown

```bash
./2_down_environment.sh
```

The demonstrator is stopped with `Ctrl+C`. It does not start CARLA and does not
create network interfaces.

## 12. Known limitations

- CARLA is not deterministic and 10 blocks do not establish generalizability.
- `vcan0` is virtual and does not reproduce physical arbitration/bitrate.
- ECU and session models are synthetic and shadow-only.
- The curvature reference is privileged offline; its operational authority is
  zero.
- The IDS has false positives; rDEADLINE was not exercised; rOOD is absent.
- The demonstrator replays recorded data; it is not a live simulation.
- One preserved S06 smoke has no `vehicle_state` and is not replayable.
- The release has no physical-vehicle validation.

## 13. Reference commands summary

| Goal | Needs CARLA? | Needs `vcan0`? | Command |
|---|---|---|---|
| Unit tests | no | no | `.venv/bin/python -m unittest discover -v` |
| Browser self-test | no | no | open `/selftest.html` |
| Regenerate analysis | no | no | `analyze.py --output /tmp/...` |
| Regenerate figures | no | no | `figures.py --output /tmp/...` |
| Demo | no | no | `server.py` |
| New campaign | yes | yes | `run_campaign.py` |
