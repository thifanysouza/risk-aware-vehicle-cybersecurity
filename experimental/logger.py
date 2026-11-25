import hashlib
import json
import os
from pathlib import Path

from .events import validate_event


class RunLogger:
    """Incremental JSONL writer with duplicate detection and final checksums."""

    def __init__(self, run_dir, manifest, flush_every=1):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=False)
        (self.run_dir / "sensors").mkdir()
        self.flush_every = max(1, int(flush_every))
        self._event_ids = set()
        self._writes = 0
        self._files = {
            "events": (self.run_dir / "events.jsonl").open("x", buffering=1),
            "ground_truth": (self.run_dir / "ground_truth.jsonl").open("x", buffering=1),
        }
        self._write_json_atomic(self.run_dir / "manifest.json", manifest)

    @staticmethod
    def _write_json_atomic(path, value):
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
        os.replace(temporary, path)

    def _append(self, stream, record, detect_duplicate=True):
        validate_event(record)
        event_id = record["event_id"]
        if detect_duplicate and event_id in self._event_ids:
            raise ValueError(f"duplicate event_id: {event_id}")
        self._event_ids.add(event_id)
        self._files[stream].write(json.dumps(record, sort_keys=True) + "\n")
        self._writes += 1
        if self._writes % self.flush_every == 0:
            self.flush()

    def append_event(self, record):
        self._append("events", record)

    def append_ground_truth(self, record):
        self._append("ground_truth", record)

    def append_sensor(self, sensor_name, record):
        validate_event(record)
        if sensor_name not in self._files:
            path = self.run_dir / "sensors" / f"{sensor_name}.jsonl"
            self._files[sensor_name] = path.open("x", buffering=1)
        self._append(sensor_name, record)

    def flush(self):
        for handle in self._files.values():
            handle.flush()
            os.fsync(handle.fileno())

    def close(self, summary=None):
        if any(not handle.closed for handle in self._files.values()):
            self.flush()
            for handle in self._files.values():
                handle.close()
        if summary is not None:
            self._write_json_atomic(self.run_dir / "summary.json", summary)
        checksum_lines = []
        for path in sorted(self.run_dir.rglob("*")):
            if path.is_file() and path.name != "SHA256SUMS":
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                checksum_lines.append(f"{digest}  {path.relative_to(self.run_dir)}")
        (self.run_dir / "SHA256SUMS").write_text("\n".join(checksum_lines) + "\n")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close({"status": "failed" if exc_type else "complete"})
