"""Read-only adapters for the six historical evaluations."""
import csv
from pathlib import Path

import numpy as np

SEQUENCES = ("desk_3", "camera_shake_1", "ceiling_1")
ORB_STATES = dict(enumerate(("not_started", "initializing", "tracking", "recently_lost",
                             "lost", "tracking")))
ORB_DESK = {"No images yet": 0, "Initializing": 1, "Tracking OK": 2,
            "Recently lost": 3, "Lost": 4, "Tracking KLT": 5, "System not ready": -1}


def nearest(sorted_values, query):
    right = np.clip(np.searchsorted(sorted_values, query), 0, len(sorted_values) - 1)
    left = np.maximum(0, right - 1)
    return np.where(abs(query - sorted_values[left]) <= abs(query - sorted_values[right]),
                    left, right)


def pose_file(path):
    rows = [line.split() for line in path.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    poses = np.asarray(rows, dtype=float).reshape(len(rows), 8)
    if not np.isfinite(poses).all() or np.any(np.diff(poses[:, 0]) <= 0):
        raise ValueError(f"Nonfinite, duplicate or unordered poses in {path}")
    norm = np.linalg.norm(poses[:, 4:], axis=1)
    if np.any(abs(norm - 1) > 0.001):
        raise ValueError(f"Invalid quaternion in {path}")
    poses[:, 4:] /= norm[:, None]
    return poses


def sequence(work, name, config):
    folder = work / "eth3d" / name
    frames = [line.split() for line in (folder / "rgb.txt").read_text().splitlines()
              if line.strip() and not line.lstrip().startswith("#")]
    stamps = np.array([float(row[0]) for row in frames])
    if not len(stamps) or not np.isfinite(stamps).all() or np.any(np.diff(stamps) <= 0):
        raise ValueError(f"Invalid frame timestamps for {name}")
    gt = pose_file(folder / "groundtruth.txt")
    ix = nearest(gt[:, 0], stamps)
    delta = gt[ix, 0] - stamps
    return dict(name=name, stamps=stamps, times=stamps - stamps[0], frames=frames,
                source={"frame_list": str(folder / "rgb.txt"),
                        "ground_truth": str(folder / "groundtruth.txt"),
                        "calibration": str(folder / "calibration.txt")},
                gt=gt[ix], gt_delta=delta, valid=abs(delta) <= config["gt_tolerance_s"])


def load_run(work, seq, model, config):
    name = seq["name"]
    outputs = work.parent / "outputs"
    desk = name == "desk_3"
    orb = model == "ORB-SLAM3"
    if orb and desk:
        folder = work / "orb_tracking_diagnostic"
        paths = {"exported_map_unknown": folder / "KeyFrameTrajectory.txt"}
        log = outputs / model / "desk_3_ORB-SLAM3_frame_diagnostics.csv"
    elif orb:
        folder = work / "stress-runs" / name / "orb"
        paths = {p.stem.removesuffix("_trajectory"): p
                 for p in sorted(folder.glob("map_*_trajectory.txt"))}
        log = folder / "tracking_frames.csv"
    else:
        folder = work / "mast-native-runs" / ("full-512" if desk else f"{name}-384")
        paths = {"exported_map": folder / f"{name}.txt"}
        log = folder / "frame_states.csv"
    with log.open(newline="") as stream:
        raw_log = list(csv.DictReader(stream))
    stamp_key = "input_stamp" if orb and not desk else "eth3d_timestamp"
    logged = np.array([float(row[stamp_key]) for row in raw_log])
    if logged.shape != seq["stamps"].shape or not np.allclose(
            logged, seq["stamps"], rtol=0, atol=config["source_tolerance_s"]):
        raise ValueError(f"Frame log does not match input manifest: {log}")
    if orb:
        codes = [ORB_DESK[row["tracking_state"]] if desk else int(row["state"])
                 for row in raw_log]
        states = [ORB_STATES.get(code, "not_started" if code == -1 else "unknown") for code in codes]
    else:
        states = [{"INIT": "initializing", "TRACKING": "tracking", "RELOC": "relocalizing"}
                  .get(row["mode_out"], "unknown") for row in raw_log]
    maps = {}
    for key, path in paths.items():
        poses = pose_file(path)
        ids = nearest(seq["stamps"], poses[:, 0])
        if (np.any(abs(seq["stamps"][ids] - poses[:, 0]) > config["source_tolerance_s"])
                or np.any(np.diff(ids) <= 0)):
            raise ValueError(f"Invalid source-frame join: {path}")
        maps[key] = (ids, poses)
    if not maps:
        raise ValueError(f"No trajectory artifacts for historical run: {folder}")
    return dict(model=model, name=name, maps=maps, states=np.array(states), raw_log=raw_log,
                source_paths={key: str(path) for key, path in paths.items()}, log=str(log),
                run_id=f"{name}__{model}", commit="4452a3c" if orb else "e6f4e3d",
                configuration=("monocular diagnostic" if orb and desk else
                               "monocular atlas evaluation" if orb else
                               "calibrated 512 px" if desk else "calibrated 384 px"),
                map_inventory=("only the exported map is available" if orb and desk else
                               "retained atlas export" if orb else "single trajectory export"))
