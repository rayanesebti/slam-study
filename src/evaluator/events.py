"""Provisional evidence-based rules for historical state and final pose streams."""
from itertools import groupby
import math

import numpy as np


def operational(times, states, config, raw_log=None):
    events = []
    # State samples describe the interval up to the next input. The last one is censored.
    tracking = np.flatnonzero(states == "tracking")
    if not len(tracking):
        startup = ["initializing", "not_started"]
        if config.get("f01_allow_known_nontracking", False):
            startup.extend(["recently_lost", "lost", "relocalizing"])
        if times[-1] >= config.get("f01_min_observation_s", 0.) and np.isin(states, startup).all():
            events.append(event("F01", 0., times[-1], None,
                                {"states": sorted(set(states)), "input_count": len(states)}, True))
        return events
    first = tracking[0]
    if times[first] >= config["initialization_delay_s"]:
        events.append(event("F02", 0., times[first], times[first],
                            {"first_tracking_frame": int(first),
                             "threshold_s": config["initialization_delay_s"]}))
    failures = ("initializing", "not_started", "recently_lost", "lost", "relocalizing")
    i = first + 1
    while i < len(states):
        if states[i] not in failures:
            i += 1
            continue
        start = i
        observed = []
        while i < len(states):
            if states[i] in failures:
                observed.append(i)
                i += 1
                continue
            recovery = i
            while i < len(states) and states[i] == "tracking":
                i += 1
            if i == recovery:
                break
            if times[i - 1] - times[recovery] >= config["recovery_s"]:
                break
        else:
            recovery = len(states)
        recovered = (recovery < len(states) and i > recovery
                     and times[i - 1] - times[recovery] >= config["recovery_s"])
        unknown = i < len(states) and states[i] == "unknown"
        stop = float(times[recovery] if recovered else times[min(i, len(times) - 1)])
        duration = stop - times[start]
        if ((recovered and duration >= config["loss_min_s"]) or
                (not recovered and duration >= config.get("f04_min_observation_s", 0.))):
            evidence = {"state_counts": {state: sum(states[j] == state for j in observed)
                                         for state in sorted(set(states[observed]))},
                        "threshold_s": config["loss_min_s"],
                        "recovery_confirmation_s": config["recovery_s"]}
            if raw_log:
                evidence["relocalization_requests"] = sum(
                    raw_log[j].get("relocalization_requested") == "1" for j in observed)
                evidence["map_ids"] = sorted({raw_log[j]["map_id"] for j in observed
                                               if "map_id" in raw_log[j]})
            if unknown and not recovered:
                evidence["recovery_indeterminate"] = "unknown tracker state"
            events.append(event("F03" if recovered else "F04" if not unknown else "F03/F04",
                                times[start], stop, stop if recovered else None,
                                evidence, not recovered))
    return events


def event(label, start, stop, recovery, evidence, censored=False):
    return dict(label=label, start_s=float(start), end_s=float(stop),
                duration_s=float(stop - start), severity={"duration_s": float(stop - start)},
                recovery_s=float(recovery) if recovery is not None else None,
                end_censored=bool(censored), evidence=evidence)


def episodes(rows, signal, threshold, label, config):
    """Threshold a supported scalar series. Missing evidence terminates observation."""
    active = []
    recovered_at = None

    def close(recovery):
        if not active:
            return None
        start, end = active[0][0], active[-1][1]
        if active[-1][0] - start < config["persistence_s"] or len(active) < 2:
            return None
        peak = max(active, key=lambda sample: sample[2])
        evidence = dict(signal=signal, peak=peak[2], peak_support_s=list(peak[:2]),
                        entry_threshold=threshold, recovery_threshold=threshold * config["recovery_ratio"],
                        recovery_confirmation_s=config["recovery_s"], supported_samples=len(active))
        result = event(label, start, recovery if recovery is not None else end,
                       recovery, evidence, recovery is None)
        result["severity"]["peak"] = peak[2]
        return result

    last_end = None
    last_start = None
    for start, end, value in rows:
        if (last_end is not None and (start > last_end + config["max_pose_gap_s"]
                                      or start < last_start)) or value is None or not math.isfinite(value):
            result = close(None)
            if result:
                yield result
            active, recovered_at = [], None
            last_end = last_start = None
            continue
        last_end, last_start = end, start
        if value > threshold or (active and value > threshold * config["recovery_ratio"]):
            active.append((start, end, value))
            recovered_at = None
        elif active:
            if recovered_at is None:
                recovered_at = start
            if start - recovered_at >= config["recovery_s"]:
                result = close(recovered_at)
                if result:
                    yield result
                active, recovered_at = [], None
    result = close(None)
    if result:
        yield result


def geometric(poses, pairs, windows, config, support=None, support_spans=None):
    result = []
    if support is None:
        support = {}
    support.update({f"F{i:02}": 0 for i in range(5, 15)})

    def count(label, samples):
        for start, end, value in samples:
            if value is not None and math.isfinite(value):
                support[label] += 1
                if support_spans is not None:
                    support_spans.setdefault(label, []).append((start, end))
    shortest = config["window_seconds"][0]
    for name, key in (("position_ape_m", "inaccurate_position_m"),
                      ("orientation_ape_deg", "inaccurate_orientation_deg")):
        count("F13", ((p["time_s"], p["time_s"], p[name]) for p in poses))
        for _, group in groupby(poses, key=lambda row: row.get("support_segment")):
            result.extend(episodes(((p["time_s"], p["time_s"], p[name]) for p in group),
                                   name, config[key], "F13", config))
    for width, group in groupby(windows, key=lambda row: row["window_s"]):
        group = list(group)
        signals = [("orientation_slope_deg_s", "rotation_drift_deg_s", "F08"),
                   ("position_slope_m_s", "translation_drift_m_s", "F09")]
        if width == shortest:
            signals.extend([("translation_freeze_score", "freeze_score", "F05"),
                            ("orientation_freeze_score", "freeze_score", "F05"),
                            ("stationary_estimated_path_m", "spurious_position_m", "F14"),
                            ("stationary_estimated_rotation_deg", "spurious_orientation_deg", "F14"),
                            ("scale_log_slope_abs_s", "scale_log_slope_threshold", "F06")])
        options = {**config, "freeze_score": 1 - config["freeze_ratio"],
                   "scale_log_slope_threshold": math.log1p(config["scale_change_ratio"]) / width}
        previous = None
        for row in group:
            travel, path = row.get("matched_gt_path_m"), row.get("estimated_path_m")
            if travel is not None and path is not None:
                if travel >= config["min_gt_travel_m"]:
                    row["translation_freeze_score"] = 1 - path / travel
                if travel <= config["stationary_position_m"]:
                    row["stationary_estimated_path_m"] = path
            gt_rotation = row.get("gt_rotation_deg")
            if gt_rotation is not None:
                if gt_rotation >= config["freeze_min_gt_angle_deg"]:
                    row["orientation_freeze_score"] = 1 - row["estimated_rotation_deg"] / gt_rotation
                if gt_rotation <= config["stationary_orientation_deg"]:
                    row["stationary_estimated_rotation_deg"] = row["estimated_rotation_deg"]
            scale = row.get("local_scale_raw")
            if scale and row["local_scale_fit_rmse_m"] <= config["scale_fit_max_residual_m"]:
                row["local_log_scale"] = math.log(scale)
                if (previous is not None and "local_log_scale" in previous
                        and row.get("support_segment") == previous.get("support_segment")):
                    delta = row["local_log_scale"] - previous["local_log_scale"]
                    row["scale_log_change"] = delta
                    row["scale_log_slope_abs_s"] = abs(delta) / (row["start_s"] - previous["start_s"])
                    if width == shortest:
                        count("F07", [(previous["support_start_s"], row["support_end_s"], delta)])
                    if width == shortest and abs(delta) > math.log1p(config["scale_change_ratio"]):
                        result.append(event("F07", previous["support_start_s"], row["support_end_s"],
                                            None, {"log_scale_change": delta,
                                                   "threshold": math.log1p(config["scale_change_ratio"]),
                                                   "onset": "bounded by overlapping local fits",
                                                   "previous_scale_fit_rmse_m": previous["local_scale_fit_rmse_m"],
                                                   "current_scale_fit_rmse_m": row["local_scale_fit_rmse_m"]}))
            previous = row
        for name, key, label in signals:
            count(label, ((row.get("support_start_s", row["start_s"]),
                           row.get("support_end_s", row["end_s"]), row.get(name))
                          for row in group))
            for _, segment in groupby(group, key=lambda row: row.get("support_segment")):
                result.extend(episodes(((r.get("support_start_s", r["start_s"]),
                                         r.get("support_end_s", r["end_s"]), r.get(name))
                                        for r in segment), name, options[key], label, config))
    consecutive = [pair for pair in pairs if pair["family"] == "consecutive"]
    for pair in consecutive:
        p, r = pair["translation_rpe_m"], pair["rotation_rpe_deg"]
        count("F10", [(pair["start_s"], pair["end_s"], r if math.isfinite(r) else p)])
        pair["translation_residual_rate_m_s"] = p / pair["delta_s"]
        pair["rotation_residual_rate_deg_s"] = r / pair["delta_s"]
        if p > config["jump_position_m"] or r > config["jump_orientation_deg"]:
            result.append(event("F10", pair["start_s"], pair["end_s"], None,
                                {**pair, "position_threshold_m": config["jump_position_m"],
                                 "orientation_threshold_deg": config["jump_orientation_deg"]}))
    # Alternation of signed residual velocity is stronger evidence of jitter
    # than a large residual speed alone.
    for channel, unit, threshold in (
            ("translation", "m", config["jitter_position_m_s"]),
            ("rotation", "deg", config["jitter_orientation_deg_s"])):
        key = f"{channel}_residual_world_{unit}"
        samples = []
        for a, b, c in zip(consecutive, consecutive[1:], consecutive[2:]):
            value = None
            if a["end_frame"] == b["start_frame"] and b["end_frame"] == c["start_frame"]:
                rates = [np.asarray(p[key]) / p["delta_s"] for p in (a, b, c)]
                left, right = rates[1] - rates[0], rates[2] - rates[1]
                if np.isfinite(left).all() and np.isfinite(right).all():
                    value = float(min(np.linalg.norm(left), np.linalg.norm(right))
                                  if left @ right < 0 else 0.)
            b[f"{channel}_jitter_proxy_{unit}_s"] = value
            samples.append((b["start_s"], c["end_s"], value))
        count("F11", samples)
        result.extend(episodes(samples, f"{channel}_jitter_proxy_{unit}_s", threshold, "F11", config))

    by_frame = {p["frame_id"]: p for p in poses}
    if len(config["rpe_seconds"]) < 2:
        return result
    long_horizon = max(config["rpe_seconds"])
    local_horizon = min(config["rpe_seconds"], key=lambda horizon: abs(horizon - 1))
    if local_horizon == long_horizon:
        local_horizon = min(config["rpe_seconds"])
    local_pairs = [p for p in pairs if p["family"] == "seconds" and p["horizon"] == local_horizon]
    long_min_ratio = config.get("f12_long_min_ratio", config["translation_rpe_ratio"])
    local_max_ratio = config.get("f12_local_max_ratio", config["translation_rpe_ratio"])
    for pair in pairs:
        if pair["family"] != "seconds" or pair["horizon"] != long_horizon:
            continue
        end = by_frame[pair["end_frame"]]
        local = [p for p in local_pairs if pair["start_s"] <= p["start_s"]
                 and p["end_s"] <= pair["end_s"]
                 and p["translation_rpe_ratio"] is not None
                 and math.isfinite(p["translation_rpe_ratio"])]
        enough = (len(local) >= config["min_window_poses"]
                  and math.isfinite(end["position_ape_m"])
                  and pair["translation_rpe_ratio"] is not None
                  and math.isfinite(pair["translation_rpe_ratio"]))
        count("F12", [(pair["start_s"], pair["end_s"], 1.)] if enough else [])
        if (enough and end["position_ape_m"] > config["inaccurate_position_m"]
                and pair["translation_rpe_ratio"] > long_min_ratio
                and np.median([p["translation_rpe_ratio"] for p in local])
                <= local_max_ratio):
            result.append(event("F12", pair["start_s"], pair["end_s"], None,
                                {**pair, "endpoint_ape_m": end["position_ape_m"],
                                 "local_pair_count": len(local), "local_horizon_s": local_horizon,
                                 "local_median_rpe_ratio": float(np.median(
                                     [p["translation_rpe_ratio"] for p in local])),
                                 "threshold_ratio": config["translation_rpe_ratio"]}))
    return result
