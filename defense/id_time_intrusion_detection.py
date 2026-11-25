import json
import sys

from collections import deque
import math


MAX_CAN_ID = 0x1FFFFFFF
TIMING_WINDOW_SIZE = 10
SIGMA_MULTIPLIER = 3.0
MIN_TIME_TOLERANCE_SECONDS = 1e-6


def normalize_can_id(value):
    """Return a canonical integer CAN ID.

    Statistics files produced from candump use hexadecimal strings without a
    ``0x`` prefix (for example ``600`` and ``60D``). Runtime messages already
    expose integer arbitration IDs. Both boundaries are normalized here.
    """
    if isinstance(value, bool):
        raise ValueError("boolean is not a valid CAN ID")
    if isinstance(value, int):
        can_id = value
    elif isinstance(value, str):
        text = value.strip()
        if not text or text.startswith(("+", "-")):
            raise ValueError(f"invalid CAN ID representation: {value!r}")
        if text.lower().startswith("0x"):
            text = text[2:]
        if not text:
            raise ValueError(f"invalid CAN ID representation: {value!r}")
        try:
            can_id = int(text, 16)
        except ValueError as exc:
            raise ValueError(f"invalid CAN ID representation: {value!r}") from exc
    else:
        raise ValueError(f"invalid CAN ID type: {type(value).__name__}")

    if not 0 <= can_id <= MAX_CAN_ID:
        raise ValueError(f"CAN ID out of range: {can_id}")
    return can_id

class QueueStats:
    def __init__(self, maxlen=10):
        self.queue = deque(maxlen=maxlen)
        self._sum = 0
        self._sum_sq = 0

    def add(self, value):
        if len(self.queue) == self.queue.maxlen:
            old_value = self.queue[0]
            self._sum -= old_value
            self._sum_sq -= old_value * old_value
        self.queue.append(value)
        self._sum += value
        self._sum_sq += value * value

    def mean(self):
        if not self.queue:
            return 0
        return self._sum / len(self.queue)

    def std(self):
        if len(self.queue) < 2:
            return 0
        n = len(self.queue)
        mean = self._sum / n
        variance = (self._sum_sq / n) - (mean * mean)
        return math.sqrt(max(0, variance))  # max prevents floating point errors

    def get_values(self):
        return list(self.queue)

    def __len__(self):
        return len(self.queue)

class IdTimeIntrusionDetection():
    """Statistical IDS that flags CAN messages whose inter-arrival time deviates from a baseline."""

    def __init__(self):
        self.known_ids = set()
        self.can_ids_statistics = {}
        self.reset()

    def reset(self):
        """Clear runtime state while preserving the loaded calibration."""
        self.intrusion_counter = {}
        self.regular_counter = 0
        self.running_statistics = {}
        self._last_line_count = 0
        self._last_alert = ""

    def load(self, path=None):
        """Load baseline CAN ID timing statistics from a JSON file."""
        with open(path, 'r') as f:
            raw_statistics = json.load(f)

        can_ids_statistics = {}
        for raw_id, statistics in raw_statistics.items():
            can_id = normalize_can_id(raw_id)
            if can_id in can_ids_statistics:
                raise ValueError(f"duplicate CAN ID after normalization: 0x{can_id:X}")
            can_ids_statistics[can_id] = statistics

        self.known_ids = set(can_ids_statistics)
        print(f"self.known_ids = {self.known_ids}")
        self.can_ids_statistics = can_ids_statistics
        self.reset()

    def _record_intrusion(self, can_id, *, unknown_id=False):
        self.intrusion_counter[can_id] = self.intrusion_counter.get(can_id, 0) + 1
        self.print_results(id=unknown_id, time=not unknown_id)

    def run(self, message):
        """Evaluate a single CAN message and update intrusion/regular counters."""
        id = normalize_can_id(message.arbitration_id)

        if id not in self.known_ids:
            self._record_intrusion(id, unknown_id=True)
            return

        if self.can_ids_statistics[id]['msg_type'] == "periodic":
            try:
                timestamp = float(message.timestamp)
            except (TypeError, ValueError):
                self._record_intrusion(id)
                return
            if not math.isfinite(timestamp):
                self._record_intrusion(id)
                return

            if id not in self.running_statistics:
                self.running_statistics[id] = {
                    'last_timestamp': timestamp,
                    'intervals': QueueStats(maxlen=TIMING_WINDOW_SIZE),
                }
            else:
                state = self.running_statistics[id]
                interval = timestamp - state['last_timestamp']
                if interval <= 0:
                    self._record_intrusion(id)
                    return
                state['last_timestamp'] = timestamp
                state['intervals'].add(interval)

                if len(state['intervals']) == TIMING_WINDOW_SIZE:
                    expected_mean = float(
                        self.can_ids_statistics[id]["mean_timestamp_diff"]
                    )
                    expected_std = float(
                        self.can_ids_statistics[id]["std_timestamp_diff"]
                    )
                    tolerance = max(
                        SIGMA_MULTIPLIER * expected_std,
                        MIN_TIME_TOLERANCE_SECONDS,
                    )
                    mean_anomaly = (
                        abs(state['intervals'].mean() - expected_mean) > tolerance
                    )
                    jitter_anomaly = state['intervals'].std() > tolerance
                    if mean_anomaly or jitter_anomaly:
                        self._record_intrusion(id)
                        return

        self.regular_counter += 1
        self.print_results()

    def print_results(self, id: bool = False, time: bool = False):
        RESET  = "\033[0m"
        RED    = "\033[91m"
        YELLOW = "\033[93m"
        CYAN   = "\033[96m"
        DIM    = "\033[2m"
        SEP    = DIM + "─" * 44 + RESET

        if id:
            self._last_alert = f"{RED}[ALERT] Unknown CAN ID detected{RESET}"
        elif time:
            self._last_alert = f"{RED}[ALERT] Timing anomaly detected{RESET}"

        lines = [SEP]
        if self._last_alert:
            lines.append(self._last_alert)
        lines.append(
            f"Regular messages : {CYAN}{self.regular_counter}{RESET}"
        )
        total = sum(self.intrusion_counter.values())
        lines.append(
            f"Total intrusions : {(RED if total else CYAN)}{total}{RESET}"
        )
        if self.intrusion_counter:
            lines.append(f"{YELLOW}Intrusion counts :{RESET}")
            display_counts = {
                f"0x{can_id:X}": count
                for can_id, count in self.intrusion_counter.items()
            }
            for json_line in json.dumps(display_counts, indent=2).splitlines():
                lines.append(f"  {json_line}")
        lines.append(SEP)

        # Overwrite the previous block in-place
        if self._last_line_count > 0:
            sys.stdout.write(f"\033[{self._last_line_count}A")
            for _ in range(self._last_line_count):
                sys.stdout.write("\033[2K\n")
            sys.stdout.write(f"\033[{self._last_line_count}A")

        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()
        self._last_line_count = len(lines)
