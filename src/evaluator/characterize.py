"""Compute image and GT characteristics independently of all SLAM outputs."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation, Slerp

from evaluate import HERE, json_file, json_lines
from historical import SEQUENCES, pose_file

CONDITIONS = {
    "near_pure_rotation": ("linear_velocity_m_s", "angular_velocity_deg_s"),
    "fast_translation": ("linear_velocity_m_s",),
    "fast_rotation": ("angular_velocity_deg_s",),
    "low_texture": ("corners_per_mp", "grid_occupancy"),
    "low_brightness": ("brightness_mean",),
    "lighting_change": ("brightness_histogram_change_per_s", "brightness_mean_abs_change_per_s"),
    "dark_clipping": ("dark_fraction",),
    "highlight_clipping": ("bright_fraction",),
    "directional_blur_proxy": ("laplacian_variance", "gradient_anisotropy_ratio", "corners_per_mp"),
    "low_rotation_compensated_parallax": ("parallax_median_deg",),
    "low_track_survival": ("track_survival",),
}


def gt_at_frames(gt, stamps, max_bracket):
    """Interpolate only inside short valid GT brackets. Keep bracket width for audit."""
    if len(gt) < 2:
        raise ValueError("At least two ground-truth poses are required")
    right = np.clip(np.searchsorted(gt[:, 0], stamps), 1, len(gt) - 1)
    left = right - 1
    lo, hi = gt[left, 0], gt[right, 0]
    width = hi - lo
    exact = np.isclose(stamps, lo, rtol=0, atol=1e-9) | np.isclose(stamps, hi, rtol=0, atol=1e-9)
    valid = (stamps >= lo) & (stamps <= hi) & ((width <= max_bracket) | exact)
    positions = np.full((len(stamps), 3), np.nan)
    rotations = np.full((len(stamps), 3, 3), np.nan)
    alpha = ((stamps[valid] - lo[valid]) / width[valid])[:, None]
    positions[valid] = (1 - alpha) * gt[left[valid], 1:4] + alpha * gt[right[valid], 1:4]
    if valid.any():
        rotations[valid] = Slerp(gt[:, 0], Rotation.from_quat(gt[:, 4:]))(stamps[valid]).as_matrix()
    return positions, rotations, valid, np.where(valid, np.where(exact, 0., width), np.nan)


def image_data(image, config):
    h, w = image.shape[:2]
    if w != config["image_width_px"]:
        width = config["image_width_px"]
        image = cv2.resize(image, (width, max(1, round(h * width / w))),
                           interpolation=cv2.INTER_AREA if width < w else cv2.INTER_LINEAR)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    value = gray.astype(np.float32) / 255
    corners = cv2.goodFeaturesToTrack(gray, maxCorners=config["max_corners"],
                                      qualityLevel=config["corner_quality"],
                                      minDistance=config["corner_min_distance_px"])
    corners = corners if corners is not None else np.empty((0, 1, 2), np.float32)
    gy, gx = np.gradient(value)
    tensor = np.array([[np.mean(gx * gx), np.mean(gx * gy)],
                       [np.mean(gx * gy), np.mean(gy * gy)]])
    eigen = np.linalg.eigvalsh(tensor)
    height, width = gray.shape
    grid_x = (corners[:, 0, 0] * config["grid_columns"] / width).astype(int)
    grid_y = (corners[:, 0, 1] * config["grid_rows"] / height).astype(int)
    cells = config["grid_columns"] * config["grid_rows"]
    grid = np.bincount(grid_y * config["grid_columns"] + grid_x, minlength=cells)
    histogram = np.histogram(value, bins=32, range=(0, 1))[0] / value.size
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    features = dict(corner_count=len(corners), corners_per_mp=len(corners) * 1e6 / value.size,
                    corner_count_capped=len(corners) == config["max_corners"],
                    grid_occupancy=float(np.mean(grid > 0)), grid_corner_counts=grid.tolist(),
                    grid_cell_count=cells, brightness_mean=float(value.mean()),
                    brightness_p10_p50_p90=np.percentile(value, [10, 50, 90]),
                    dark_fraction=float(np.mean(value <= config["dark_pixel_max"])),
                    bright_fraction=float(np.mean(value >= config["bright_pixel_min"])),
                    hsv_saturation_mean=float(hsv[:, :, 1].mean() / 255),
                    laplacian_variance=float(cv2.Laplacian(value, cv2.CV_32F).var()),
                    gradient_energy=float(eigen.sum()),
                    gradient_anisotropy_ratio=float(eigen[0] / eigen[1]) if eigen[1] > 1e-12 else None)
    return gray, corners, histogram, features, (width / w, height / h)


def parallax_angles(source, target, intrinsics, rotation_target_source):
    inverse = np.linalg.inv(intrinsics)
    rays_a = np.column_stack((source, np.ones(len(source)))) @ inverse.T
    rays_b = np.column_stack((target, np.ones(len(target)))) @ inverse.T
    predicted = rays_a @ rotation_target_source.T
    cross = np.linalg.norm(np.cross(predicted, rays_b), axis=1)
    dot = np.einsum("ij,ij->i", predicted, rays_b)
    return np.rad2deg(np.arctan2(cross, dot))


def correspondences(previous, current, corners, config):
    if not len(corners):
        return np.empty((0, 2)), np.empty((0, 2)), dict(attempted_tracks=0, valid_tracks=0,
                                                        forward_tracks=0, track_survival=None)
    patch = config["lk_patch_px"]
    options = dict(winSize=(patch, patch), maxLevel=config["lk_pyramid_levels"])
    target, status, lk_error = cv2.calcOpticalFlowPyrLK(previous, current, corners, None, **options)
    height, width = current.shape
    forward = (status.ravel().astype(bool) & np.isfinite(target[:, 0]).all(axis=1)
               & (target[:, 0, 0] >= 0) & (target[:, 0, 0] < width)
               & (target[:, 0, 1] >= 0) & (target[:, 0, 1] < height))
    source, target = corners[forward], target[forward]
    stats = dict(attempted_tracks=len(corners), forward_tracks=len(source),
                 valid_tracks=0, track_survival=0., fb_error_median_px=None,
                 lk_patch_error_median_gray_levels=None)
    if not len(source):
        return source.reshape(0, 2), target.reshape(0, 2), stats
    backward, back_status, _ = cv2.calcOpticalFlowPyrLK(current, previous, target, None, **options)
    fb_error = np.linalg.norm(backward[:, 0] - source[:, 0], axis=1)
    checked = back_status.ravel().astype(bool) & np.isfinite(fb_error)
    keep = checked & (fb_error <= config["max_fb_error_px"])
    stats.update(backward_checked_tracks=int(checked.sum()), valid_tracks=int(keep.sum()),
                 track_survival=float(keep.sum() / len(corners)),
                 fb_error_median_px=float(np.median(fb_error[checked])) if checked.any() else None,
                 fb_error_p90_px=float(np.percentile(fb_error[checked], 90)) if checked.any() else None,
                 lk_patch_error_median_gray_levels=float(np.median(lk_error.ravel()[forward][keep]))
                 if keep.any() else None)
    return source[keep, 0], target[keep, 0], stats


def condition_flags(row, config):
    def compare(name, op, threshold):
        value = row.get(name)
        return None if value is None or not np.isfinite(value) else bool(op(value, config[threshold]))

    def both(*items):
        return None if None in items else all(items)

    low = np.less_equal
    high = np.greater_equal
    return dict(
        near_pure_rotation=both(compare("linear_velocity_m_s", low, "pure_rotation_max_m_s"),
                                compare("angular_velocity_deg_s", high, "pure_rotation_min_deg_s")),
        fast_translation=compare("linear_velocity_m_s", high, "fast_translation_m_s"),
        fast_rotation=compare("angular_velocity_deg_s", high, "fast_rotation_deg_s"),
        low_texture=both(compare("corners_per_mp", low, "low_texture_corners_per_mp"),
                         compare("grid_occupancy", low, "low_grid_occupancy")),
        low_brightness=compare("brightness_mean", low, "low_brightness"),
        lighting_change=both(compare("brightness_histogram_change_per_s", high, "lighting_change_per_s"),
                             compare("brightness_mean_abs_change_per_s", high,
                                     "lighting_mean_change_per_s")),
        dark_clipping=compare("dark_fraction", high, "dark_fraction"),
        highlight_clipping=compare("bright_fraction", high, "bright_fraction"),
        directional_blur_proxy=both(compare("laplacian_variance", low, "low_laplacian_variance"),
                                    compare("gradient_anisotropy_ratio", low, "blur_max_anisotropy_ratio"),
                                    compare("corners_per_mp", high, "blur_min_corners_per_mp")),
        low_rotation_compensated_parallax=compare("parallax_median_deg", low, "low_parallax_deg"),
        low_track_survival=compare("overlap_proxy", low, "low_track_survival"))


def characterize(folder, config):
    rows = [line.split() for line in (folder / "rgb.txt").read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    stamps = np.array([float(row[0]) for row in rows])
    if not len(stamps) or not np.isfinite(stamps).all() or np.any(np.diff(stamps) <= 0):
        raise ValueError(f"Invalid input clock in {folder}")
    gt = pose_file(folder / "groundtruth.txt")
    positions, rotations, valid_gt, bracket = gt_at_frames(gt, stamps, config["max_gt_bracket_s"])
    fx, fy, cx, cy = np.loadtxt(folder / "calibration.txt")
    if not np.isfinite([fx, fy, cx, cy]).all() or min(fx, fy) <= 0:
        raise ValueError(f"Invalid ETH3D intrinsics in {folder}")
    camera = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.]])
    previous = None
    previous_shape = None
    for i, (stamp, image_path) in enumerate(rows):
        image = cv2.imread(str(folder / image_path), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Cannot decode {folder / image_path}")
        if previous_shape is not None and image.shape != previous_shape:
            raise ValueError(f"Inconsistent resolution in {folder}")
        previous_shape = image.shape
        gray, corners, histogram, features, (sx, sy) = image_data(image, config)
        row = dict(frame_id=i, timestamp_s=float(stamp), time_s=stamps[i] - stamps[0], image=image_path,
                   width_px=gray.shape[1], height_px=gray.shape[0], gt_valid=bool(valid_gt[i]),
                   gt_bracket_s=bracket[i], pair_status="first_frame",
                   motion_status="first_frame", parallax_status="first_frame", **features)
        if previous is not None:
            previous_gray, previous_corners, previous_histogram, previous_mean = previous
            dt = stamps[i] - stamps[i - 1]
            row.update(pair_start_timestamp_s=stamps[i - 1], pair_end_timestamp_s=stamps[i],
                       delta_s=dt, pair_status="gap", motion_status="gap", parallax_status="gap")
            if dt <= config["max_pair_gap_s"]:
                source, target, quality = correspondences(previous_gray, gray, previous_corners, config)
                row.update(quality, pair_status="supported", motion_status="missing_gt",
                           parallax_status="missing_gt",
                           brightness_signed_mean_change_per_s=(row["brightness_mean"] - previous_mean) / dt,
                           brightness_mean_abs_change_per_s=abs(row["brightness_mean"] - previous_mean) / dt,
                           brightness_histogram_change_per_s=float(
                               0.5 * np.abs(histogram - previous_histogram).sum() / dt))
                if len(previous_corners) >= config["min_tracks"]:
                    row["overlap_proxy"] = quality["track_survival"]
                if len(source):
                    row["image_displacement_median_px"] = float(np.median(np.linalg.norm(target - source, axis=1)))
                    cell_x = (source[:, 0] * config["grid_columns"] / gray.shape[1]).astype(int)
                    cell_y = (source[:, 1] * config["grid_rows"] / gray.shape[0]).astype(int)
                    row["track_grid_occupancy"] = (len(np.unique(cell_y * config["grid_columns"] + cell_x))
                                                   / row["grid_cell_count"])
                if valid_gt[i - 1] and valid_gt[i]:
                    relative = rotations[i].T @ rotations[i - 1]
                    omega = np.rad2deg(Rotation.from_matrix(relative).magnitude()) / dt
                    row.update(motion_status="supported", motion_gt_endpoints=2,
                               pair_max_gt_bracket_s=max(bracket[i - 1], bracket[i]),
                               linear_velocity_m_s=float(np.linalg.norm(positions[i] - positions[i - 1]) / dt),
                               angular_velocity_deg_s=float(omega), parallax_status="insufficient_tracks")
                    if len(source) >= config["min_tracks"]:
                        scaled_camera = np.diag([sx, sy, 1.]) @ camera
                        scaled_camera[:2, 2] += [(sx - 1) / 2, (sy - 1) / 2]
                        angles = parallax_angles(source, target, scaled_camera, relative)
                        row.update(parallax_status="supported", parallax_tracks=len(angles),
                                   parallax_median_deg=float(np.median(angles)),
                                   parallax_p90_deg=float(np.percentile(angles, 90)))
        row["conditions"] = condition_flags(row, config)
        previous = gray, corners, histogram, row["brightness_mean"]
        yield row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=HERE.parent / "ok-s/work/eth3d")
    parser.add_argument("--config", type=Path, default=HERE / "configs/conditions.json")
    parser.add_argument("--output", type=Path, default=HERE / "sequence_features")
    parser.add_argument("--sequence", action="append", help="sequence directory under --data")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    profile = dict(version=2, config=config, opencv=cv2.__version__)
    profile["profile_id"] = hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()[:12]
    args.output.mkdir(parents=True, exist_ok=True)
    cv2.setNumThreads(1)
    for name in args.sequence or SEQUENCES:
        if Path(name).name != name or name in {".", ".."}:
            parser.error("Sequence must be a single dataset directory name")
        folder = args.output / name
        folder.mkdir(exist_ok=True)
        rows = list(characterize(args.data / name, config))
        json_lines(folder / "frames.jsonl", rows)
        conditions = {key: dict(supported=sum(r["conditions"][key] is not None for r in rows),
                                positive=sum(r["conditions"][key] is True for r in rows))
                      for key in CONDITIONS}
        json_file(folder / "summary.json", dict(sequence=name, frames=len(rows),
                                               duration_s=rows[-1]["time_s"], conditions=conditions,
                                               profile_id=profile["profile_id"]))
        report = [f"# {name}", "", "| Condition proxy | Positive frames | Supported / input frames |",
                  "|---|---:|---:|"]
        report.extend(f"| {key} | {value['positive']} | {value['supported']} / {len(rows)} |"
                      for key, value in conditions.items())
        (folder / "report.md").write_text("\n".join(report) + "\n")
        print(f"{name}: characterized {len(rows)} inputs", flush=True)
    json_file(args.output / "profile.json", profile)


if __name__ == "__main__":
    main()
