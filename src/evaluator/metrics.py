"""Trajectory metrics. Each call evaluates a single map and trajectory product."""
import numpy as np
from scipy.spatial.transform import Rotation

from historical import nearest


def similarity(source, target, config):
    if len(source) < config["min_alignment_poses"]:
        return None, "insufficient matched poses"
    x = source - source.mean(axis=0)
    y = target - target.mean(axis=0)
    if np.linalg.norm(np.ptp(target, axis=0)) < config["min_alignment_span_m"]:
        return None, "insufficient GT translation"
    singular = np.linalg.svd(y.T @ x, compute_uv=False)
    if singular[0] == 0 or singular[1] / singular[0] < config["min_alignment_singular_ratio"]:
        return None, "ill-conditioned position fit"
    u, singular, vt = np.linalg.svd(y.T @ x)
    signs = np.array([1., 1., np.linalg.det(u @ vt)])
    rotation = (u * signs) @ vt
    scale = float(singular @ signs / np.sum(x * x))
    translation = target.mean(axis=0) - scale * rotation @ source.mean(axis=0)
    residual = np.linalg.norm(scale * x @ rotation.T - y, axis=1)
    return dict(scale=scale, rotation=rotation, translation=translation,
                singular_ratio=float(singular[1] / singular[0]),
                fit_rmse_m=float(np.sqrt(np.mean(residual ** 2)))), None


def stats(values):
    values = np.asarray(values)
    values = values[np.isfinite(values)]
    if not len(values):
        return dict(count=0, rmse=None, median=None, p95=None, maximum=None)
    return dict(count=len(values), rmse=float(np.sqrt(np.mean(values ** 2))),
                median=float(np.median(values)), p95=float(np.percentile(values, 95)),
                maximum=float(values.max()))


def angle(matrix):
    return np.rad2deg(Rotation.from_matrix(matrix).magnitude())


def slope(time, values):
    return float(np.polyfit(time - time[0], values, 1)[0]) if len(time) >= 2 else None


def motion_pairs(t, distance, segments, config):
    """Choose forward endpoints only within one continuous supported segment."""
    for segment in np.unique(segments):
        ix = np.flatnonzero(segments == segment)
        start = ix[:-1]
        yield "consecutive", None, start, ix[1:]
        for family, axis, horizons, tolerance in (
                ("seconds", t, config["rpe_seconds"], config["pair_time_tolerance_s"]),
                ("meters", distance, config["rpe_meters"], config["pair_distance_tolerance_m"])):
            for horizon in horizons:
                end = ix[nearest(axis[ix], axis[start] + horizon)]
                valid = ((end > start) &
                         (abs(axis[end] - axis[start] - horizon) <= tolerance))
                yield family, horizon, start[valid], end[valid]


def evaluate(seq, ids, poses, states, config, alignment, continuity=None):
    matched = seq["valid"][ids]
    ids, poses = ids[matched], poses[matched]
    t, gt = seq["times"][ids], seq["gt"][ids]
    target = gt[:, 1:4]
    fit = np.ones(len(t), dtype=bool) if alignment == "global" else t <= config["reference_s"]
    transform, reason = similarity(poses[fit, 1:4], target[fit], config)
    summary = dict(alignment=alignment, matched_poses=len(t), fit_poses=int(fit.sum()),
                   fit_time_s=[float(t[fit][0]), float(t[fit][-1])] if fit.any() else None,
                   transform=transform, reason=reason)
    # Rotation RPE is gauge invariant and remains available if position alignment fails.
    raw_rotation = Rotation.from_quat(poses[:, 4:]).as_matrix() if len(t) else np.empty((0, 3, 3))
    gt_rotation = Rotation.from_quat(gt[:, 4:]).as_matrix() if len(t) else np.empty((0, 3, 3))
    aligned = None
    ape_p = np.full(len(t), np.nan)
    ape_r = np.full(len(t), np.nan)
    if transform is not None:
        rotation = transform["rotation"]
        aligned = transform["scale"] * poses[:, 1:4] @ rotation.T + transform["translation"]
        ape_p = np.linalg.norm(aligned - target, axis=1)
        ape_r = angle(gt_rotation.transpose(0, 2, 1) @ rotation @ raw_rotation)
    pose_rows = [dict(frame_id=int(i), timestamp_s=float(seq["stamps"][i]), time_s=float(tm),
                      position_ape_m=float(p), orientation_ape_deg=float(r))
                 for i, tm, p, r in zip(ids, t, ape_p, ape_r)]
    summary.update(position_ape_m=stats(ape_p), orientation_ape_deg=stats(ape_r))
    # Integration uses original matched GT motion across intervening input frames.
    gt_steps = np.linalg.norm(np.diff(seq["gt"][:, 1:4], axis=0), axis=1)
    distance = np.r_[0., np.cumsum(gt_steps)][ids]
    # Models with no tracking-state stream can supply a graph continuity mask.
    # This is metric support only and does not describe operational tracking.
    usable = states == "tracking" if continuity is None else continuity
    unsupported = np.r_[0, np.cumsum(~seq["valid"] | ~usable)]
    broken = ((np.diff(t) > config["max_pose_gap_s"]) |
              (unsupported[ids[1:] + 1] != unsupported[ids[:-1]]))
    segments = np.r_[0, np.cumsum(broken)] if len(t) else np.empty(0, dtype=int)
    for row, segment in zip(pose_rows, segments):
        row["support_segment"] = int(segment)
    pairs = []
    for family, horizon, start, end in motion_pairs(t, distance, segments, config):
        if not len(start):
            continue
        gt_relative = gt_rotation[start].transpose(0, 2, 1) @ gt_rotation[end]
        estimate_relative = raw_rotation[start].transpose(0, 2, 1) @ raw_rotation[end]
        relative_error_rotation = gt_relative.transpose(0, 2, 1) @ estimate_relative
        rotation_residual = np.rad2deg(Rotation.from_matrix(relative_error_rotation).as_rotvec())
        # Rotate residual vectors into the common GT world basis before time differencing.
        rotation_residual_world = np.einsum("nij,nj->ni", gt_rotation[end], rotation_residual)
        rpe_r = np.linalg.norm(rotation_residual, axis=1)
        gt_step = target[end] - target[start]
        gt_local = np.einsum("nij,nj->ni", gt_rotation[start].transpose(0, 2, 1), gt_step)
        if aligned is not None:
            delta = (poses[end, 1:4] - poses[start, 1:4]) * transform["scale"]
            estimate_local = np.einsum("nij,nj->ni", raw_rotation[start].transpose(0, 2, 1), delta)
            translation_residual_world = np.einsum(
                "nij,nj->ni", gt_rotation[start], estimate_local - gt_local)
            rpe_p = np.linalg.norm(translation_residual_world, axis=1)
            estimate_step = np.linalg.norm(delta, axis=1)
        else:
            rpe_p = estimate_step = np.full(len(start), np.nan)
            translation_residual_world = np.full((len(start), 3), np.nan)
        for k, (i, j) in enumerate(zip(start, end)):
            travel = float(distance[j] - distance[i])
            pairs.append(dict(family=family, horizon=horizon, start_frame=int(ids[i]),
                              end_frame=int(ids[j]), start_s=float(t[i]), end_s=float(t[j]),
                              delta_s=float(t[j] - t[i]), gt_travel_m=travel,
                              translation_rpe_m=float(rpe_p[k]), rotation_rpe_deg=float(rpe_r[k]),
                              translation_rpe_ratio=float(rpe_p[k] / travel)
                              if travel >= config["min_gt_travel_m"] else None,
                              translation_residual_world_m=translation_residual_world[k].tolist(),
                              rotation_residual_world_deg=rotation_residual_world[k].tolist(),
                              gt_step_m=float(np.linalg.norm(gt_step[k])),
                              estimated_step_m=float(estimate_step[k]),
                              gt_angle_deg=float(angle(gt_relative[k])),
                              estimated_angle_deg=float(angle(estimate_relative[k]))))
    windows = []
    for width in config["window_seconds"]:
        for start in np.arange(0, seq["times"][-1] - width + 1e-9, config["window_step_s"]):
            indices = np.flatnonzero((t >= start) & (t <= start + width))
            supported = (len(indices) >= config["min_window_poses"]
                         and (t[indices[-1]] - t[indices[0]]) >= width * config["min_window_span_fraction"]
                         and segments[indices[0]] == segments[indices[-1]])
            row = dict(start_s=float(start), end_s=float(start + width), window_s=width,
                       count=len(indices), supported=bool(supported))
            windows.append(row)
            if not supported:
                continue
            ix = indices
            travel = float(distance[ix[-1]] - distance[ix[0]])
            paired_travel = float(np.linalg.norm(np.diff(target[ix], axis=0), axis=1).sum())
            row.update(support_start_s=float(t[ix[0]]), support_end_s=float(t[ix[-1]]),
                       support_segment=int(segments[ix[0]]),
                       gt_travel_m=travel, matched_gt_path_m=paired_travel,
                       gt_rotation_deg=float(angle(gt_rotation[ix[:-1]].transpose(0, 2, 1)
                                                   @ gt_rotation[ix[1:]]).sum()),
                       estimated_rotation_deg=float(angle(raw_rotation[ix[:-1]].transpose(0, 2, 1)
                                                          @ raw_rotation[ix[1:]]).sum()))
            local, local_reason = similarity(poses[ix, 1:4], target[ix], config)
            row["local_fit_reason"] = local_reason
            if local:
                row.update(local_scale_raw=local["scale"], local_scale_fit_rmse_m=local["fit_rmse_m"],
                           local_scale_condition=local["singular_ratio"])
            if aligned is not None:
                path = float(np.linalg.norm(np.diff(aligned[ix], axis=0), axis=1).sum())
                row.update(position_median_m=float(np.median(ape_p[ix])),
                           orientation_median_deg=float(np.median(ape_r[ix])),
                           position_slope_m_s=slope(t[ix], ape_p[ix]),
                           orientation_slope_deg_s=slope(t[ix], ape_r[ix]),
                           estimated_path_m=path,
                           scale_path_ratio=path / paired_travel
                           if paired_travel >= config["min_gt_travel_m"] else None,
                           local_scale_ratio=transform["scale"] / local["scale"] if local else None)
    return summary, pose_rows, pairs, windows
