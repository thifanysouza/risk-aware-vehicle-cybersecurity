# Phase 9 demonstrator

Offline, read-only web interface for the recorded experiments.

```bash
.venv/bin/python reproduction/phase9/server.py
```

Open `http://127.0.0.1:8765`.

Options:

```bash
.venv/bin/python reproduction/phase9/server.py --results /path/to/results
.venv/bin/python reproduction/phase9/server.py --port 8766
```

The default results directory is
`/mnt/yes-carla/risk-aware-cybersecurity/results`; it can also be set with
`RA9_RESULTS`.

No CARLA, SocketCAN, root privileges, internet, Node.js or extra packages are
required. The server only reads recorded artifacts.

Documentation:

- `docs/risk-aware-cybersecurity/DEMONSTRATOR_ARCHITECTURE.md`
- `docs/risk-aware-cybersecurity/DEMONSTRATOR_USER_GUIDE.md`
- `docs/risk-aware-cybersecurity/DEMO_SCRIPT.md`
- `docs/risk-aware-cybersecurity/PHASE_9_REPORT.md`

Browser self-test: `http://127.0.0.1:8765/selftest.html`.

Tests:

```bash
.venv/bin/python -m unittest tests.test_phase9_demonstrator -v
```
