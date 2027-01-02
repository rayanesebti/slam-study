"""Normalize validated runner artifacts without inventing tracker state."""
import csv
import json
from pathlib import Path

import numpy as np

from evaluate import json_lines
from historical import ORB_STATES, nearest, pose_file


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def canonical_vggt(raw_rows, frames):
    by_id = {frame["frame_id"]: frame["timestamp_s"] for frame in frames}
    newest = {}
    previous = -1
    for row in raw_rows:
        key = row["frame_id"]
        pose = np.asarray(row["pose"], dtype=float)
        if (key not in by_id or row["timestamp_s"] != by_id[key] or key < previous
                or pose.shape != (7,) or not np.isfinite(pose).all()
                or not np.isclose(np.linalg.norm(pose[3:]), 1., atol=1e-5)):
            raise ValueError("Invalid VGGT-SLAM final pose or source frame order")
        if key in newest and newest[key]["submap_id"] == row["submap_id"]:
            raise ValueError("Repeated pose within one submap")
        newest[key] = row
        previous = key
    return list(newest.values())


def standardize(trial, model, sequence, frames):
    raw = trial / "raw"
    ids = np.array([f["frame_id"] for f in frames])
    stamps = np.array([f["timestamp_s"] for f in frames])
    state = [dict(frame_id=int(i), timestamp_s=float(stamp), tracker_state=None, expected_pose=None)
             for i, stamp in zip(ids, stamps)]
    signals = dict.fromkeys(("online_poses", "availability_times", "tracker_states", "expected_outputs",
                             "keyframe_selection", "map_ids", "submap_ids", "map_resets",
                             "relocalizations", "loop_closures", "optimization"), "unavailable")
    if model == "VGGT-SLAM":
        final = canonical_vggt(rows(raw / "final.jsonl"), frames)
        events = rows(raw / "events.jsonl")
        requests = [event for event in events if event["kind"] == "keyframe_decision"]
        if [e["frame_id"] for e in requests] != ids.tolist():
            raise ValueError("Incomplete keyframe selection log")
        expected = {r["frame_id"] for r in requests if r["selected"]}
        if expected != {r["frame_id"] for r in final}:
            raise ValueError("Selected and final keyframe ids differ")
        for sample, decision in zip(state, requests):
            sample["expected_pose"] = decision["selected"]
        online = rows(raw / "online.jsonl")
        if {r["frame_id"] for r in online} != expected:
            raise ValueError("Online committed pose coverage differs from selected keyframes")
        json_lines(trial / "online.jsonl", online)
        for key in ("online_poses", "availability_times", "expected_outputs", "keyframe_selection",
                    "map_ids", "submap_ids", "loop_closures", "optimization"):
            signals[key] = "recorded"
    else:
        orb = model == "ORB-SLAM3"
        log = raw / ("tracking_frames.csv" if orb else "frame_states.csv")
        with log.open(newline="") as stream:
            trace = list(csv.DictReader(stream))
        logged = np.array([float(row["input_stamp" if orb else "eth3d_timestamp"]) for row in trace])
        if logged.shape != stamps.shape or not np.allclose(logged, stamps, atol=1e-5, rtol=0.):
            raise ValueError("Incomplete or mismatched tracker log")
        for sample, row in zip(state, trace):
            sample["raw_log"] = row
            sample["tracker_state"] = (ORB_STATES.get(int(row["state"]), "unknown") if orb else
                                      {"INIT": "initializing", "TRACKING": "tracking", "RELOC": "relocalizing"}
                                      .get(row["mode_out"], "unknown"))
            if orb:
                sample["map_id"] = row.get("map_id")
        signals["tracker_states"] = "recorded"
        if orb:
            signals["map_ids"] = "tracker and retained atlas export"
            sources = {p.stem.removesuffix("_trajectory"): p for p in raw.glob("map_*_trajectory.txt")}
            if not (raw / "maps.csv").is_file():
                raise ValueError("Missing ORB-SLAM3 atlas inventory")
        else:
            signals["relocalizations"] = "request flag recorded in frame trace"
            sources = {"exported_map": raw / f"{sequence}.txt"}
        final = []
        for map_id, path in sorted(sources.items()):
            poses = pose_file(path)
            joined = nearest(stamps, poses[:, 0])
            if np.any(abs(stamps[joined] - poses[:, 0]) > 1e-5) or np.any(np.diff(joined) <= 0):
                raise ValueError(f"Invalid source frame join in {path}")
            final.extend(dict(frame_id=int(ids[i]), timestamp_s=float(stamps[i]), map_id=map_id,
                              submap_id=None, product="final", pose=pose[1:].tolist(),
                              availability_elapsed_s=None) for i, pose in zip(joined, poses))
    json_lines(trial / "final.jsonl", final)
    json_lines(trial / "frame_evidence.jsonl", state)
    signals["final_poses"] = "recorded" if final else "valid empty export"
    return signals


def load_for_evaluation(trial, seq):
    """Development comparison requires the entire shared input sequence."""
    manifest = json.loads((trial / "manifest.json").read_text())
    if manifest["status"] != "validated_artifacts" or manifest["sequence"] != seq["name"]:
        raise ValueError(f"Trial is incomplete or belongs to another sequence: {trial}")
    frames = rows(trial / "input.jsonl")
    evidence = rows(trial / "frame_evidence.jsonl")
    stamps = np.asarray([row["timestamp_s"] for row in frames])
    frame_ids = list(range(len(seq["stamps"])))
    if (not np.array_equal(stamps, seq["stamps"])
            or [row["frame_id"] for row in frames] != frame_ids
            or [row["frame_id"] for row in evidence] != frame_ids):
        raise ValueError("Comparison trials must contain the full source sequence in order")
    final = rows(trial / "final.jsonl")
    torch_memory = None
    events_path = trial / "raw/events.jsonl"
    if manifest["model"] == "VGGT-SLAM" and events_path.is_file():
        completed = next((row for row in rows(events_path) if row["kind"] == "run_complete"), {})
        torch_memory = {key: completed[key] for key in (
            "torch_peak_allocated_bytes", "torch_peak_reserved_bytes")} if completed else None
    maps = {}
    for map_id in sorted({row["map_id"] for row in final}):
        group = [row for row in final if row["map_id"] == map_id]
        ids = np.array([row["frame_id"] for row in group], dtype=int)
        poses = np.array([[row["timestamp_s"], *row["pose"]] for row in group])
        if (not np.isfinite(poses).all() or np.any(np.diff(ids) <= 0)
                or not np.array_equal(seq["stamps"][ids], poses[:, 0])):
            raise ValueError("Invalid canonical final trajectory")
        maps[map_id] = (ids, poses)
    model = manifest["model"]
    vggt = model == "VGGT-SLAM"
    expected = np.array([row["expected_pose"] for row in evidence], dtype=object)
    first_available = {}
    if manifest["signals"].get("online_poses") == "recorded":
        for row in rows(trial / "online.jsonl"):
            frame = row["frame_id"]
            pose = np.asarray(row["pose"])
            elapsed = row["availability_elapsed_s"]
            if (type(frame) is not int or not 0 <= frame < len(stamps)
                    or row["timestamp_s"] != stamps[frame] or pose.shape != (7,)
                    or not np.isfinite(pose).all() or not np.isclose(np.linalg.norm(pose[3:]), 1.)
                    or elapsed is None or not np.isfinite(elapsed) or elapsed < 0):
                raise ValueError("Invalid online pose or availability timestamp")
            group = first_available.setdefault(row["map_id"], {})
            if frame not in group or elapsed < group[frame]["availability_elapsed_s"]:
                group[frame] = row
    first_available = {key: [group[i] for i in sorted(group)]
                       for key, group in first_available.items()}
    return dict(first_available=first_available, name=seq["name"], model=model, run_id=f"{seq['name']}__{model}",
                states=np.array([row["tracker_state"] or "unknown" for row in evidence]),
                raw_log=[row.get("raw_log", {}) for row in evidence], maps=maps,
                continuity=np.ones(len(stamps), dtype=bool) if vggt else None,
                expected=expected.astype(bool) if all(x is not None for x in expected) else None,
                frame_evidence=evidence,
                pose_metadata={(row["map_id"], row["frame_id"]): row for row in final},
                source_paths={map_id: str(trial / "final.jsonl") for map_id in maps},
                log=str(trial / "frame_evidence.jsonl"),
                commit=manifest["repository"]["commit"], configuration=manifest["settings"],
                map_inventory="optimized connected graph; submap identifiers retained" if vggt
                else "validated run export",
                execution_status=manifest["execution_status"], trial_manifest=str(trial / "manifest.json"),
                requested_seed=manifest["requested_seed"], seed_policy=manifest["seed_policy"],
                recorded_signals=manifest["signals"], elapsed_s=manifest["elapsed_s"],
                sampled_peak_board_mib=manifest["sampled_peak_board_mib"], torch_memory=torch_memory)
