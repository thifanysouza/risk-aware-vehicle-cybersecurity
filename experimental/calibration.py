import math
import statistics
from collections import defaultdict


def calibrate_intervals(messages, minimum_intervals=10):
    timestamps = defaultdict(list)
    for message in messages:
        can_id = int(message["can_id"])
        timestamp = float(message["socketcan_timestamp"])
        if not math.isfinite(timestamp):
            raise ValueError("SocketCAN timestamps must be finite")
        timestamps[can_id].append(timestamp)
    result = {}
    for can_id, values in timestamps.items():
        if any(right <= left for left, right in zip(values, values[1:])):
            raise ValueError(f"timestamps for 0x{can_id:X} are not strictly increasing")
        intervals = [right - left for left, right in zip(values, values[1:])]
        if len(intervals) < minimum_intervals:
            continue
        result[f"{can_id:X}"] = {
            "mean_timestamp_diff": statistics.fmean(intervals),
            "std_timestamp_diff": statistics.pstdev(intervals),
            "msg_type": "periodic",
            "sample_count": len(intervals),
            "minimum_interval": min(intervals),
            "maximum_interval": max(intervals),
        }
    return result


def calibrate_runs(runs, minimum_intervals=10):
    """Calibrate without creating artificial intervals across run boundaries."""
    intervals_by_id = defaultdict(list)
    for messages in runs:
        timestamps = defaultdict(list)
        for message in messages:
            can_id = int(message["can_id"])
            timestamp = float(message["socketcan_timestamp"])
            if not math.isfinite(timestamp):
                raise ValueError("SocketCAN timestamps must be finite")
            timestamps[can_id].append(timestamp)
        for can_id, values in timestamps.items():
            if any(right <= left for left, right in zip(values, values[1:])):
                raise ValueError(f"timestamps for 0x{can_id:X} are not strictly increasing")
            intervals_by_id[can_id].extend(
                right - left for left, right in zip(values, values[1:])
            )
    result = {}
    for can_id, intervals in intervals_by_id.items():
        if len(intervals) < minimum_intervals:
            continue
        result[f"{can_id:X}"] = {
            "mean_timestamp_diff": statistics.fmean(intervals),
            "std_timestamp_diff": statistics.pstdev(intervals),
            "msg_type": "periodic",
            "sample_count": len(intervals),
            "minimum_interval": min(intervals),
            "maximum_interval": max(intervals),
        }
    return result
