import time
import uuid
from dataclasses import dataclass


@dataclass
class Emission:
    emission_id: str
    can_id: int
    payload: bytes
    monotonic_time: float
    origin: str
    experimental_label: str
    consumed: bool = False


class ProvenanceLedger:
    def __init__(self, match_window_seconds=0.05, monotonic=time.monotonic):
        self.match_window_seconds = float(match_window_seconds)
        self._monotonic = monotonic
        self._emissions = []

    def record(self, can_id, payload, origin="legitimate_controller", experimental_label="legitimate", monotonic_time=None):
        emission = Emission(
            emission_id=str(uuid.uuid4()),
            can_id=int(can_id),
            payload=bytes(payload),
            monotonic_time=self._monotonic() if monotonic_time is None else float(monotonic_time),
            origin=origin,
            experimental_label=experimental_label,
        )
        self._emissions.append(emission)
        return emission

    def match(self, can_id, payload, monotonic_time=None):
        now = self._monotonic() if monotonic_time is None else float(monotonic_time)
        candidates = [
            item for item in self._emissions
            if not item.consumed
            and item.can_id == int(can_id)
            and item.payload == bytes(payload)
            and 0 <= now - item.monotonic_time <= self.match_window_seconds
        ]
        if not candidates:
            return {"status": "unknown", "emission_id": None}
        if len(candidates) > 1:
            return {"status": "ambiguous", "emission_id": None}
        candidates[0].consumed = True
        return {"status": "matched", "emission_id": candidates[0].emission_id}
