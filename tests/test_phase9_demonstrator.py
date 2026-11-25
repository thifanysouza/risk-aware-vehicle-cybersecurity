"""Phase 9 demonstrator tests: data loading, synchronization, provenance, offline start."""

import hashlib
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from reproduction.phase9.server import Application, Handler, STATIC

ROOT = Path(__file__).resolve().parents[1]


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1))


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")


def vehicle_state(frame, moment, x, y):
    return {
        "event_type": "vehicle_state",
        "simulation_frame": frame,
        "simulation_time": moment,
        "vehicle_state": {
            "position": {"x": x, "y": y, "z": 0.0},
            "orientation": {"yaw": 0.0, "pitch": 0.0, "roll": 0.0},
            "speed": 5.0,
            "acceleration": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
    }


def control_row(kind, frame, field, steer):
    payload = {"steer": steer, "throttle": 0.2, "brake": 0.0, "gear": 0, "reverse": False,
               "hand_brake": False, "manual_gear_shift": False}
    return {"event_type": kind, "simulation_frame": frame, field: payload}


def make_run(root, condition, run_id, xs, risk=False, replay=False):
    directory = root / "phase8" / "runs" / run_id
    directory.mkdir(parents=True, exist_ok=True)
    manifest = {
        "run_id": run_id,
        "condition": condition,
        "scenario_id": "S03",
        "repetition": 101,
        "started_utc": "2026-11-25T00:00:00+00:00",
        "code": {"head": "4d9b44e61b5f600acbf455bb449e6b8911519bdd", "worktree_dirty": True},
        "config_sha256": "a" * 64,
        "condition_features": {
            "authentication": condition in ("M03", "M05"),
            "ids": condition in ("M02",),
            "mitigation": condition in ("M04", "M05", "M06"),
            "replay": condition not in ("M01", "M06"),
        },
    }
    write_json(directory / "manifest.json", manifest)
    write_json(directory / "summary.json", {
        "frames": len(xs),
        "final_yaw_degree": 0.0,
        "displacement_m": 1.0,
        "maximum_speed_mps": 5.0,
        "replay_events": 1 if replay else 0,
        "replay_commands_accepted": 1 if replay else 0,
        "replay_commands_rejected": 0,
        "safety_timeout_events": 0,
    })
    events = []
    for index, x in enumerate(xs):
        frame = 1000 + index
        events.append(vehicle_state(frame, index * 0.05, x, 10.0 + index * 0.1))
        events.append(control_row("intended_control", frame, "intended_control", 0.1 * index))
        events.append(control_row("received_control", frame, "received_control", 0.1 * index))
        events.append(control_row("control_applied", frame, "applied_control", 0.1 * index))
        if risk:
            events.append({
                "event_type": "risk_mitigation",
                "simulation_frame": frame,
                "simulation_time": index * 0.05,
                "rcan": 0.2 if condition == "M04" else 0.0,
                "rdeadline": 0.0,
                "rcurv": None if index == 0 else 0.5,
                "rttc": 0.25,
                "response": "LATERAL_PROTECTION" if index == 2 else "NOMINAL",
                "reason": "persistent_curvature_mismatch" if index == 2 else "no_evidence",
                "alpha_lateral": 0.5 if index == 2 else 0.0,
                "alpha_longitudinal": 0.0,
                "shadow": False,
                "coverage": {"ratio": 0.75 if index == 0 else 1.0, "count": 3 if index == 0 else 4,
                             "total": 4, "available": {"can": True, "deadline": True, "curv": False, "ttc": True}},
                "final_control": {"steer": 0.0, "throttle": 0.2, "brake": 0.0},
                "reference_status": "operational",
            })
    write_jsonl(directory / "events.jsonl", events)
    if replay:
        write_jsonl(directory / "ground_truth.jsonl", [
            {"event_type": "replay_event", "simulation_frame": 1002, "simulation_time": 0.1,
             "experimental_label": "replay", "replay_index": 0},
            {"event_type": "replay_event", "simulation_frame": 1003, "simulation_time": 0.15,
             "experimental_label": "replay", "replay_index": 1},
        ])
    return directory


def build_fixture(root):
    runs = []
    runs.append(make_run(root, "M01", "S03-M01-r101-20261125T000000Z-00000001", [0.0, 1.0, 2.0]))
    runs.append(make_run(root, "M01", "S03-M01-r102-20261125T000001Z-00000001", [2.0, 3.0, 4.0]))
    runs.append(make_run(root, "M04", "S03-M04-r101-20261125T000002Z-00000001", [0.0, 2.0, 4.0, 6.0], risk=True, replay=True))
    write_json(root / "phase8" / "analysis.json", {
        "campaign": {"code_head": "4d9b44e", "blocks": 1},
        "bootstrap": {"samples": 10000, "seed": 20261125},
        "runs": [
            {"run_id": "S03-M01-r101-20261125T000000Z-00000001", "max_lateral_deviation_m": 0.1},
            {"run_id": "S03-M01-r102-20261125T000001Z-00000001", "max_lateral_deviation_m": 0.2},
            {"run_id": "S03-M04-r101-20261125T000002Z-00000001", "max_lateral_deviation_m": 1.5},
        ],
        "condition_summary": {},
        "primary_contrasts": [],
        "detection": {},
    })
    write_json(root / "phase8" / "PROVENANCE.json", {
        "campaign_manifest_sha256": "b" * 64,
        "analysis_json_sha256": "c" * 64,
    })
    write_json(root / "phase8" / "campaign_manifest.json", {
        "records": [
            {"condition": "M01", "block": 1, "run_id": "S03-M01-r101-20261125T000000Z-00000001",
             "run_dir": str(runs[0]), "problems": []},
            {"condition": "M04", "block": 1, "run_id": "S03-M04-r101-20261125T000002Z-00000001",
             "run_dir": str(runs[2]), "problems": []},
            {"condition": "M01", "block": 1, "run_id": "S03-M01-r102-20261125T000001Z-00000001",
             "run_dir": str(runs[1]), "problems": []},
        ]
    })
    return root


class DemonstratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="ra9-test-"))
        build_fixture(self.temp)
        self.app = Application(self.temp)

    def tearDown(self):
        shutil.rmtree(self.temp, ignore_errors=True)

    def test_index_loads_campaign(self):
        index = self.app.index()
        self.assertEqual(len(index), 3)
        self.assertEqual({entry["run_type"] for entry in index}, {"official"})
        self.assertEqual({entry["phase"] for entry in index}, {"phase8"})
        self.assertEqual(self.app.summary()["phase8_official"], 3)
        self.assertEqual(self.app.errors, [])

    def test_manifest_and_config_provenance(self):
        entry = next(item for item in self.app.index() if item["condition"] == "M04")
        manifest = Path(entry["path"]) / "manifest.json"
        self.assertEqual(entry["manifest_sha256"], hashlib.sha256(manifest.read_bytes()).hexdigest())
        self.assertEqual(len(entry["config_sha256"]), 64)
        self.assertEqual(entry["code_head"][:7], "4d9b44e")

    def test_frame_association_and_clock(self):
        run = self.app.run("S03-M04-r101-20261125T000002Z-00000001")
        self.assertEqual(len(run["timeline"]), len(run["frames"]))
        self.assertEqual(len(run["timeline"]), len(run["vehicle"]["x"]))
        self.assertEqual(len(run["timeline"]), len(run["controls"]["intended"]))
        self.assertEqual(run["timeline"], sorted(run["timeline"]))
        self.assertEqual(run["frames"], [1000, 1001, 1002, 1003])
        self.assertAlmostEqual(run["timeline"][1], 0.05)

    def test_replay_window_from_ground_truth(self):
        run = self.app.run("S03-M04-r101-20261125T000002Z-00000001")
        self.assertEqual(run["replay_frames"], [1002, 1003])
        self.assertEqual(run["replay_window"][0], 0.1)
        self.assertAlmostEqual(run["replay_window"][1], 0.15)
        self.assertEqual(run["adversarial_labels"], ["replay"])
        self.assertTrue(run["ground_truth_available"])
        self.assertTrue(any(item["kind"] == "attack" for item in run["timeline_events"]))

    def test_missing_risk_is_not_zero(self):
        run = self.app.run("S03-M01-r101-20261125T000000Z-00000001")
        self.assertIsNone(run["risk"])
        self.assertIsNone(run["response"])

    def test_partial_coverage_never_becomes_zero(self):
        run = self.app.run("S03-M04-r101-20261125T000002Z-00000001")
        self.assertIsNone(run["risk"]["rcurv"][0])
        self.assertEqual(run["risk"]["coverage"][0]["ratio"], 0.75)
        self.assertIsNotNone(run["risk"]["cyber"][0])
        self.assertIsNotNone(run["risk"]["integrated"][0])

    def test_reference_is_mean_of_official_m01(self):
        reference = self.app.reference()
        self.assertEqual(reference["runs"], 2)
        self.assertEqual(reference["x"], [1.0, 2.0, 3.0])
        self.assertEqual(reference["y"], [10.0, 10.1, 10.2])

    def test_broken_directory_is_reported_not_fatal(self):
        broken = self.temp / "phase8" / "runs" / "S03-M99-r101-broken"
        broken.mkdir(parents=True)
        manifest = json.loads((self.temp / "phase8" / "campaign_manifest.json").read_text())
        manifest["records"].append({"condition": "M99", "block": 1, "run_id": "S03-M99-r101-broken",
                                    "run_dir": str(broken), "problems": []})
        write_json(self.temp / "phase8" / "campaign_manifest.json", manifest)
        app = Application(self.temp)
        self.assertEqual(len(app.index()), 3)
        self.assertTrue(app.errors)

    def test_static_assets_exist(self):
        for name in ("index.html", "app.js", "core.js", "style.css", "selftest.html"):
            self.assertTrue((STATIC / name).is_file(), name)

    def test_offline_http_start_without_carla_or_vcan(self):
        Handler.app = self.app
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with urllib.request.urlopen(f"{base}/api/health", timeout=10) as response:
                health = json.load(response)
            self.assertTrue(health["ok"])
            self.assertFalse(health["carla_required"])
            self.assertFalse(health["socketcan_required"])
            self.assertEqual(health["runs"], 3)
            with urllib.request.urlopen(f"{base}/", timeout=10) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b"Risk-Aware Automotive Cybersecurity", response.read())
            with urllib.request.urlopen(f"{base}/app.js", timeout=10) as response:
                self.assertEqual(response.status, 200)
            with urllib.request.urlopen(f"{base}/api/reference", timeout=10) as response:
                self.assertEqual(len(json.load(response)["x"]), 3)
        finally:
            server.shutdown()
            server.server_close()

    def test_artifact_without_vehicle_state_is_preserved_not_playable(self):
        directory = self.temp / "phase8" / "runs" / "S03-M99-r00-smoke"
        directory.mkdir(parents=True)
        write_json(directory / "manifest.json", {
            "run_id": "S03-M99-r00-smoke", "condition": "M99", "scenario_id": "S03",
            "repetition": 0, "code": {"head": "4d9b44e"}, "config_sha256": "d" * 64,
        })
        write_json(directory / "summary.json", {"frames": 0})
        write_jsonl(directory / "events.jsonl", [{"event_type": "can_rx", "simulation_frame": 1}])
        manifest = json.loads((self.temp / "phase8" / "campaign_manifest.json").read_text())
        manifest["records"].append({"condition": "M99", "block": 1, "run_id": "S03-M99-r00-smoke",
                                    "run_dir": str(directory), "problems": []})
        write_json(self.temp / "phase8" / "campaign_manifest.json", manifest)
        app = Application(self.temp)
        entry = next(item for item in app.index() if item["run_id"] == "S03-M99-r00-smoke")
        self.assertFalse(entry["playable"])
        run = app.run("S03-M99-r00-smoke")
        self.assertEqual(run["timeline"], [])
        self.assertIn("load_error", run)
        self.assertTrue(any("no vehicle_state" in error for error in app.errors))

    def test_browser_playback_self_test(self):
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        if not chrome:
            self.skipTest("headless Chrome is not installed")
        Handler.app = self.app
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_address[1]}/selftest.html"
        profile = Path(tempfile.mkdtemp(prefix="ra9-chrome-"))
        try:
            result = subprocess.run([
                chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
                "--virtual-time-budget=4000", f"--user-data-dir={profile}", "--dump-dom", url,
            ], capture_output=True, text=True, timeout=60)
            self.assertIn("SUMMARY 19/19 PASS", result.stdout)
            self.assertNotIn("FAIL ", result.stdout)
        finally:
            server.shutdown()
            server.server_close()
            shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
