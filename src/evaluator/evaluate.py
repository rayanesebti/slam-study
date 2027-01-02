"""Generate headless evaluation artifacts for historical or development ETH3D runs."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from events import geometric, operational
from grouping import assess_capabilities, group_events
from historical import SEQUENCES, load_run, sequence
from metrics import evaluate, stats

HERE = Path(__file__).resolve().parent
PROTOCOL_VERSION = 2
LABELS = dict(enumerate((
    "Initialization failure", "Delayed initialization", "Temporary localization loss",
    "Unrecovered localization loss", "Pose freezing", "Scale drift", "Scale jump",
    "Rotational drift", "Translational drift", "Sudden pose divergence", "Pose jitter proxy",
    "Global inconsistency proxy", "Sustained inaccurate estimation", "Spurious stationary motion",
), 1))


def clean(value):
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item) for item in value]
    return value


def json_file(path, data):
    path.write_text(json.dumps(clean(data), indent=2, allow_nan=False) + "\n")


def json_lines(path, rows):
    with path.open("w") as stream:
        for row in rows:
            stream.write(json.dumps(clean(row), allow_nan=False) + "\n")


def metric_summary(points, pairs, config):
    p = np.array([row["position_ape_m"] for row in points])
    r = np.array([row["orientation_ape_deg"] for row in points])
    valid = np.isfinite(p)
    coverage = []
    for position in config["accuracy_position_m"]:
        for orientation in [None, *config["accuracy_orientation_deg"]]:
            accurate = valid & (p <= position)
            if orientation is not None:
                accurate &= r <= orientation
            coverage.append(dict(position_m=position, orientation_deg=orientation,
                                 accurate_exports=int(accurate.sum()) if valid.any() else None,
                                 evaluable_exports=int(valid.sum()),
                                 fraction_of_evaluable_exports=float(accurate.sum() / valid.sum())
                                 if valid.any() else None, expected_accuracy_coverage=None))
    horizons = {"consecutive": [None], "seconds": config["rpe_seconds"], "meters": config["rpe_meters"]}
    rpe = []
    for family, values in horizons.items():
        for horizon in values:
            group = [row for row in pairs if row["family"] == family and row["horizon"] == horizon]
            normalized = [row["translation_rpe_ratio"] for row in group
                          if row["translation_rpe_ratio"] is not None
                          and math.isfinite(row["translation_rpe_ratio"])]
            rpe.append(dict(family=family, horizon=horizon, pairs=len(group),
                            normalized_translation_exceedances=sum(
                                value > config["translation_rpe_ratio"] for value in normalized)
                            if normalized else None,
                            one_second_rotation_exceedances=sum(
                                row["rotation_rpe_deg"] > config["rotation_rpe_deg"] for row in group)
                            if group and family == "seconds" and horizon == 1 else None,
                            **{key: stats([row[key] for row in group if row[key] is not None])
                               for key in ("translation_rpe_m", "rotation_rpe_deg",
                                           "translation_rpe_ratio", "delta_s", "gt_travel_m")}))
    above = [row for row in points if row["position_ape_m"] > config["inaccurate_position_m"]]
    above_ids = {row["frame_id"] for row in above}
    supported = [row for row in pairs if row["family"] == "consecutive"
                 and math.isfinite(row["translation_rpe_m"])]
    duration = sum(row["delta_s"] for row in supported)
    above_duration = sum(row["delta_s"] for row in supported
                         if {row["start_frame"], row["end_frame"]} <= above_ids)
    return dict(accuracy_among_exports=coverage, rpe=rpe,
                first_position_threshold_crossing_s=above[0]["time_s"] if above else None,
                above_position_threshold_count=len(above) if valid.any() else None,
                above_position_threshold_supported_s=above_duration if duration else None,
                above_position_threshold_supported_fraction=above_duration / duration if duration else None,
                supported_consecutive_interval_s=duration)


def annotate(events, seq, run_id, profile_id):
    groups = {}
    for item in events:
        groups.setdefault((item["label"], item.get("map_id"), item.get("alignment")), []).append(item)
    merged = []
    for group in groups.values():
        current = None
        for item in sorted(group, key=lambda x: x["start_s"]):
            sample = dict(start_s=item["start_s"], end_s=item["end_s"],
                          severity=item["severity"], evidence=item.pop("evidence"))
            if current is None or current["end_s"] <= item["start_s"]:
                current = {**item, "evidence": [sample]}
                merged.append(current)
                continue
            current["evidence"].append(sample)
            if item["end_s"] >= current["end_s"]:
                for key in ("end_s", "recovery_s", "end_censored"):
                    current[key] = item[key]
            current["duration_s"] = current["end_s"] - current["start_s"]
            current["severity"] = {"duration_s": current["duration_s"]}
    for index, item in enumerate(sorted(merged, key=lambda x: (x["start_s"], x["label"])), 1):
        label = item["label"]
        item.update(run_id=run_id, event_id=f"{run_id}__{index:03}", profile_id=profile_id,
                    classification=LABELS.get(int(label[1:])) if len(label) == 3 else "Uncertain recovery",
                    onset_timestamp_s=seq["stamps"][0] + item["start_s"],
                    end_timestamp_s=seq["stamps"][0] + item["end_s"],
                    recovery_timestamp_s=seq["stamps"][0] + item["recovery_s"]
                    if item["recovery_s"] is not None else None,
                    trajectory_product="final" if "map_id" in item else "tracker_state",
                    candidate_conditions=None,
                    evaluability="ambiguous" if label in {"F03/F04", "F06", "F07", "F09", "F11", "F12"}
                    else "supported by rule",
                    recovery_status="observed" if item["recovery_s"] is not None else
                    "unconfirmed" if item["end_censored"] else "not assessed")
        yield item


def markdown(report, events):
    lines = [f"# {report['run_id']}", "", f"Outcome **{report['outcome']}**", "",
             "## Coverage", ""]
    lines.extend(f"- {key} = {value if value is not None else 'unavailable'}"
                 for key, value in report["coverage"].items())
    lines.extend(["", "## Final trajectory accuracy", "",
                  "| Map | Alignment | Matched | Position RMSE (m) | Orientation RMSE (deg) | Fit issue |",
                  "|---|---|---|---|---|---|"])
    for map_id, group in report["maps"].items():
        for kind in ("global", "reference"):
            result = group[kind]
            p, r = (result[key]["rmse"] for key in ("position_ape_m", "orientation_ape_deg"))
            lines.append(f"| {map_id} | {kind} | {result['matched_poses']} | "
                         f"{format(p, '.4f') if p is not None else '—'} | "
                         f"{format(r, '.3f') if r is not None else '—'} | {result['reason'] or '—'} |")
    if report["online"]:
        lines.extend(["", "## First available pose accuracy", "",
                      "| Map | Alignment | Matched | Position RMSE (m) | Orientation RMSE (deg) |",
                      "|---|---|---:|---:|---:|"])
        for map_id, group in report["online"].items():
            for alignment in ("global", "reference"):
                result = group[alignment]
                p, r = (result[key]["rmse"] for key in ("position_ape_m", "orientation_ape_deg"))
                lines.append(f"| {map_id} | {alignment} | {result['matched_poses']} | "
                             f"{format(p, '.4f') if p is not None else '—'} | "
                             f"{format(r, '.3f') if r is not None else '—'} |")
    lines.extend(["", "## Provisional evidence records", "",
                  f"{report['evidence_record_count']} records in {report['temporal_interval_count']} "
                  "temporal intervals. Physical event identity is unresolved.", "",
                  "| Label | View | Sequence time (s) | Recovery (s) | Evidence sample |",
                  "|---|---|---|---|---|"])
    for item in events:
        recovery = f"{item['recovery_s']:.3f}" if item["recovery_s"] is not None else item["recovery_status"]
        evidence = item["evidence"][0]["evidence"]
        detail = ", ".join(f"{k}={v:.4g}" if isinstance(v, float) else f"{k}={v}"
                           for k, v in evidence.items()
                           if k in {"signal", "peak", "entry_threshold", "state_counts",
                                    "translation_rpe_m", "rotation_rpe_deg", "threshold_s",
                                    "log_scale_change", "endpoint_ape_m", "first_tracking_frame"})
        lines.append(f"| {item['label']} {item['classification']} | "
                     f"{item.get('alignment', 'state')} {item.get('map_id', '')} | "
                     f"{item['start_s']:.3f}–{item['end_s']:.3f} | {recovery} | {detail} |")
    lines.extend(["", "## Unsupported measurements", "",
                  *(f"- **{key}**. {reason}" for key, reason in report["unavailable"].items()), "",
                  "See report.json for per-view support, intervals.jsonl for temporal groups, "
                  "and events.jsonl for complete evidence."])
    return "\n".join(lines) + "\n"


def run_report(folder, seq, run, config, profile_id):
    folder.mkdir(parents=True, exist_ok=True)
    states = run["states"]
    events = operational(seq["times"], states, config, run["raw_log"])
    exported = set().union(*(set(ids) for ids, _ in run["maps"].values()))
    expected = run.get("expected")
    selected_count = int(expected.sum()) if expected is not None else None
    expected_gt_count = int((expected & seq["valid"]).sum()) if expected is not None else None
    operational_known = not np.all(states == "unknown")
    unavailable = {
        "online_pose_accuracy": "Online pose values and revisions are absent.",
        "expected_output_completion": "Adaptive output attempts are not logged independently of export.",
        "expected_accuracy_coverage": "Expected pose denominator is unknown.",
        "missing_required_output_intervals": "Export gaps alone cannot establish missing required output.",
        "wall_clock_pose_latency": "Image timestamps do not record output availability time.",
        "candidate_causes": "See the separate characterization report for scene and image associations.",
        "cross_map_motion": "Independent maps have separate gauges.",
    }
    if expected is not None:
        unavailable.pop("expected_output_completion")
        unavailable.pop("expected_accuracy_coverage")
        unavailable["missing_required_output_intervals"] = (
            "Selected keyframes define expected export support; tracking loss cannot be inferred from selection.")
    if not operational_known:
        unavailable["operational_tracker_states"] = "This model does not emit ORB-style tracking states."
    online = {}
    if run.get("first_available"):
        unavailable.pop("online_pose_accuracy")
        unavailable["wall_clock_pose_latency"] = (
            "Adapter-relative availability is recorded. An acquisition-to-availability clock is unavailable.")
        unavailable["online_relative_motion"] = "First poses may come from different graph revisions."
        for map_id, observations in run["first_available"].items():
            ids = np.array([row["frame_id"] for row in observations], dtype=int)
            poses = np.array([[row["timestamp_s"], *row["pose"]] for row in observations])
            # First commits can belong to different graph revisions. Score absolute
            # pose error without treating changes between commits as camera motion.
            online[map_id] = dict(exported_poses=len(ids), availability_elapsed_s=stats(
                [row["availability_elapsed_s"] for row in observations]))
            for alignment in ("global", "reference"):
                summary, points, _, _ = evaluate(seq, ids, poses, states, config, alignment,
                                                  continuity=np.zeros(len(states), dtype=bool))
                json_lines(folder / f"{map_id}_online_{alignment}_poses.jsonl", points)
                online[map_id][alignment] = summary
    tracked = np.flatnonzero(states == "tracking")
    coverage = dict(input_frames=len(states), gt_evaluable_inputs=int(seq["valid"].sum()),
                    exported_unique_input_frames=len(exported),
                    exported_gt_evaluable_inputs=sum(bool(seq["valid"][i]) for i in exported),
                    export_fraction=len(exported) / len(states), expected_output_count=selected_count,
                    gt_evaluable_expected_outputs=expected_gt_count,
                    expected_output_coverage=sum(bool(expected[i]) for i in exported) / selected_count
                    if selected_count else None, tracker_states=dict(Counter(states)) if operational_known else None,
                    tracked_state_fraction=float(np.mean(states == "tracking")) if operational_known else None,
                    first_tracking_time_s=seq["times"][tracked[0]] if len(tracked) else None,
                    classified_loss_events=sum(item["label"] in ("F03", "F04") for item in events)
                    if operational_known else None,
                    unrecovered_loss_onset_s=next((item["start_s"] for item in events
                                                   if item["label"] == "F04"), None),
                    longest_classified_loss_s=max((item["duration_s"] for item in events
                                                   if item["label"] in ("F03", "F04")), default=None),
                    first_export_time_s=seq["times"][min(exported)] if exported else None,
                    longest_inter_export_gap_s=np.diff(seq["times"][sorted(exported)]).max()
                    if len(exported) >= 2 else None)
    json_lines(folder / "frames.jsonl", (
        dict(frame_id=i, timestamp_s=stamp, time_s=seq["times"][i], image=seq["frames"][i][1],
             gt_valid=seq["valid"][i], gt_time_offset_s=seq["gt_delta"][i],
             gt_camera_to_world=seq["gt"][i, 1:] if seq["valid"][i] else None,
             expected_pose=expected[i] if expected is not None else None, final_export_present=i in exported,
             tracker_state=states[i] if states[i] != "unknown" else None, raw_log=run["raw_log"][i])
        for i, stamp in enumerate(seq["stamps"])))
    maps, global_points = {}, {}
    for map_id, (ids, poses) in run["maps"].items():
        map_folder = folder / map_id
        map_folder.mkdir(exist_ok=True)
        json_lines(map_folder / "trajectory.jsonl", (
            dict(frame_id=i, timestamp_s=seq["stamps"][i], time_s=seq["times"][i],
                 export_timestamp_s=pose[0], position_raw=pose[1:4], quaternion_xyzw=pose[4:],
                 convention="camera_to_world", product="final", availability_timestamp_s=None,
                 submap_id=run.get("pose_metadata", {}).get((map_id, int(i)), {}).get("submap_id"))
            for i, pose in zip(ids, poses)))
        maps[map_id] = dict(exported_poses=len(ids), export_span_s=seq["times"][ids[[0, -1]]]
                            if len(ids) else None)
        for name in ("global", "reference"):
            summary, points, pairs, windows = evaluate(seq, ids, poses, states, config, name,
                                                        continuity=run.get("continuity"))
            summary.update(metric_summary(points, pairs, config))
            if expected_gt_count and len(run["maps"]) == 1 and summary["transform"] is not None:
                for row in summary["accuracy_among_exports"]:
                    accurate = sum(expected[p["frame_id"]] and p["position_ape_m"] <= row["position_m"]
                                   and (row["orientation_deg"] is None
                                        or p["orientation_ape_deg"] <= row["orientation_deg"]) for p in points)
                    row["expected_accuracy_coverage"] = accurate / expected_gt_count
            rule_support = {}
            events.extend(dict(item, map_id=map_id, alignment=name)
                          for item in geometric(points, pairs, windows, config, rule_support))
            summary["rule_supported_samples"] = rule_support
            log_scales = np.asarray([row["local_log_scale"] for row in windows
                                     if "local_log_scale" in row])
            deviations = [abs(row["local_scale_ratio"] - 1) for row in windows
                          if row.get("local_scale_ratio") is not None]
            summary.update(supported_window_count=sum(row["supported"] for row in windows),
                           local_log_scale_std=float(np.std(log_scales)) if len(log_scales) else None,
                           maximum_local_scale_deviation=max(deviations, default=None))
            for kind, rows in (("poses", points), ("pairs", pairs), ("windows", windows)):
                json_lines(map_folder / f"{name}_{kind}.jsonl", rows)
            maps[map_id][name] = summary
            if name == "global":
                global_points[map_id] = points
    events = list(annotate(events, seq, run["run_id"], profile_id))
    json_lines(folder / "events.jsonl", events)
    intervals = group_events(events)
    json_lines(folder / "intervals.jsonl", intervals)
    final_available = any(m["global"]["transform"] is not None for m in maps.values())
    report = dict(run_id=run["run_id"], model=run["model"], sequence=seq["name"],
                  source_paths=run["source_paths"], sequence_sources=seq["source"],
                  frame_log=run["log"], base_commit=run["commit"],
                  configuration=run["configuration"], map_inventory=run["map_inventory"],
                  requested_seed=run.get("requested_seed"), seed_policy=run.get("seed_policy"),
                  recorded_signals=run.get("recorded_signals"), trial_manifest=run.get("trial_manifest"),
                  elapsed_s=run.get("elapsed_s"), sampled_peak_board_mib=run.get("sampled_peak_board_mib"),
                  torch_memory=run.get("torch_memory"),
                  execution_status=run.get("execution_status", "historical artifacts present"),
                  profile_id=profile_id, coverage=coverage, maps=maps, online=online, unavailable=unavailable,
                  evidence_record_count=len(events), evidence_labels=dict(Counter(item["label"] for item in events)),
                  temporal_interval_count=len(intervals), physical_event_count=None,
                  capabilities=assess_capabilities(coverage, maps),
                  outcome="EVENTS_DETECTED" if events else
                  "NO_FAILURE_DETECTED_ON_SUPPORTED_SIGNALS" if final_available else "INDETERMINATE")
    json_file(folder / "report.json", report)
    (folder / "report.md").write_text(markdown(report, events))
    return report, global_points


def common_support(sequence_name, products, models=("ORB-SLAM3", "MASt3R-SLAM")):
    lookups = []
    for by_map in products:
        lookup = {}
        counts = Counter()
        for map_id, rows in by_map.items():
            for row in rows:
                frame = row["frame_id"]
                counts[frame] += 1
                if math.isfinite(row["position_ape_m"]):
                    lookup[frame] = (map_id, row)
        lookups.append({key: value for key, value in lookup.items() if counts[key] == 1})
    ids = sorted(set.intersection(*(set(lookup) for lookup in lookups)))
    results = []
    for lookup in lookups:
        by_map = {}
        for frame in ids:
            map_id, row = lookup[frame]
            by_map.setdefault(map_id, []).append(row)
        results.append({map_id: {key: stats([r[key] for r in rows])
                                for key in ("position_ape_m", "orientation_ape_deg")}
                        for map_id, rows in by_map.items()})
    return dict(sequence=sequence_name, common_count=len(ids), frame_ids=ids,
                method="same frames, original per-map global fits",
                maps_by_model=dict(zip(models, results)))



def comparison_markdown(reports, comparisons):
    lines = ["# Development benchmark", "", "Position RMSE uses each map's own global Sim(3) fit. "
             "Trajectory exports and pose support vary across methods.", "",
             "| Sequence | Model | Map | Exports | GT-matched | Position RMSE (m) | Temporal groups |",
             "|---|---|---|---:|---:|---:|---:|"]
    for run in reports:
        for map_id, row in run["maps"].items():
            summary = row["global"]
            error = summary["position_ape_m"]["rmse"]
            value = f"{error:.4f}" if error is not None else "—"
            lines.append(f"| {run['sequence']} | {run['model']} | {map_id} | {row['exported_poses']} | "
                         f"{summary['matched_poses']} | {value} | {run['temporal_interval_count']} |")
    lines.extend(["", "## First available poses", "",
                  "| Sequence | Model | Map | Exports | GT-matched | Position RMSE (m) |",
                  "|---|---|---|---:|---:|---:|"])
    for run in reports:
        for map_id, row in run["online"].items():
            summary = row["global"]
            error = summary["position_ape_m"]["rmse"]
            value = f"{error:.4f}" if error is not None else "—"
            lines.append(f"| {run['sequence']} | {run['model']} | {map_id} | {row['exported_poses']} | "
                         f"{summary['matched_poses']} | {value} |")
    lines.extend(["", "## Execution and GPU memory", "",
                  "Wall time covers the adapter subprocess. ORB-SLAM3 includes source-cadence playback. "
                  "Sampled board peaks include other GPU workloads and may miss brief peaks.", "",
                  "| Sequence | Model | Wall time (s) | Sampled board peak (MiB) | PyTorch allocated peak (MiB) |",
                  "|---|---|---:|---:|---:|"])
    for run in reports:
        memory = run["torch_memory"]
        allocated = f"{memory['torch_peak_allocated_bytes'] / 2**20:.0f}" if memory else "—"
        lines.append(f"| {run['sequence']} | {run['model']} | {run['elapsed_s']:.2f} | "
                     f"{run['sampled_peak_board_mib'] or '—'} | {allocated} |")
    lines.extend(["", "## Exact common source-frame support", "",
                  "| Sequence | Models | Shared poses |", "|---|---|---:|"])
    for comparison in comparisons:
        models = ", ".join(comparison["maps_by_model"])
        lines.append(f"| {comparison['sequence']} | {models} | {comparison['common_count']} |")
    lines.extend(["", "See index.json for per-map common-support errors and per-run capabilities."])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, default=HERE.parent / "ok-s" / "work")
    parser.add_argument("--config", type=Path, default=HERE / "configs" / "provisional.json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--trial", type=Path, action="append", default=[],
                        help="validated full-sequence development trial, one per model and sequence")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    profile = dict(protocol_version=PROTOCOL_VERSION, config=config)
    profile_id = hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()[:12]
    output = (args.output or HERE / "reports" / ("development" if args.trial else "historical")).resolve()
    if args.trial and output == (HERE / "reports/historical").resolve():
        parser.error("Combined evaluation requires an output directory separate from the historical reports")
    trial_paths = {}
    for trial in args.trial:
        manifest = json.loads((trial / "manifest.json").read_text())
        name = manifest["sequence"]
        model = manifest["model"]
        if (model not in {"ORB-SLAM3", "MASt3R-SLAM", "VGGT-SLAM"}
                or name not in SEQUENCES or (name, model) in trial_paths):
            parser.error("Provide at most one validated trial per sequence and model")
        trial_paths[name, model] = trial.resolve()
    output.mkdir(parents=True, exist_ok=True)
    json_file(output / "profile.json", dict(profile_id=profile_id, **profile))
    reports, comparisons = [], []
    for name in SEQUENCES:
        seq = sequence(args.work.resolve(), name, config)
        products = []
        if args.trial:
            from trial_import import load_for_evaluation
            runs = [load_for_evaluation(trial_paths[name, model], seq)
                    for model in ("ORB-SLAM3", "MASt3R-SLAM", "VGGT-SLAM")
                    if (name, model) in trial_paths]
        else:
            runs = [load_run(args.work.resolve(), seq, model, config)
                    for model in ("ORB-SLAM3", "MASt3R-SLAM")]
        if not runs:
            continue
        for run in runs:
            report, points = run_report(output / run["run_id"], seq, run, config, profile_id)
            reports.append(report)
            products.append(points)
            print(f"{run['run_id']}: {report['temporal_interval_count']} temporal intervals, "
                  f"{report['evidence_record_count']} evidence records")
        models = [run["model"] for run in runs]
        if len(products) >= 2:
            comparisons.append(common_support(name, products, models))
        if len(products) == 3:
            from itertools import combinations
            comparisons.extend(common_support(name, [products[i], products[j]], [models[i], models[j]])
                               for i, j in combinations(range(3), 2))
    json_file(output / "index.json", dict(profile_id=profile_id, runs=reports,
                                         common_support=comparisons))
    if args.trial:
        (output / "comparison.md").write_text(comparison_markdown(reports, comparisons))


if __name__ == "__main__":
    main()
