"""Stage and execute a single immutable ETH3D trial."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import threading
import time

from evaluate import HERE, json_file, json_lines

SIGNALS = (
    "online_poses", "final_poses", "availability_times", "tracker_states", "expected_outputs",
    "keyframe_selection", "map_ids", "submap_ids", "map_resets", "relocalizations",
    "loop_closures", "optimization",
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run_text(command, cwd=None):
    result = subprocess.run(command, cwd=cwd, check=True, text=True, capture_output=True, timeout=30)
    return result.stdout.strip()


def stage_input(data, path, start, count):
    source = [(stamp, name) for stamp, name in
              (line.split() for line in (data / "rgb.txt").read_text().splitlines()
               if line.strip() and not line.lstrip().startswith("#"))]
    stamps = [float(stamp) for stamp, _ in source]
    if not all(map(math.isfinite, stamps)) or any(b <= a for a, b in zip(stamps, stamps[1:])):
        raise ValueError("Input manifest has nonfinite or unordered timestamps")
    selected = source[start:start + count] if count is not None else source[start:]
    if len(selected) < 2 or start < 0 or (count is not None and len(selected) != count):
        raise ValueError("Requested input range is out of bounds or contains fewer than two images")
    (path / "rgb").mkdir(parents=True)
    calibration = data / "calibration.txt"
    (path / "calibration.txt").write_bytes(calibration.read_bytes())
    frames = []
    for source_id, (stamp, name) in enumerate(selected, start):
        original = (data / name).resolve(strict=True)
        relative = Path("rgb") / f"{source_id:08d}{original.suffix}"
        (path / relative).symlink_to(original)
        frames.append(dict(frame_id=source_id, timestamp_token=stamp, timestamp_s=float(stamp),
                           image=str(path / relative), source=str(original), sha256=digest(original)))
    (path / "rgb.txt").write_text("".join(
        f"{row['timestamp_token']} rgb/{Path(row['image']).name}\n" for row in frames))
    (path / "orb").mkdir()
    (path / "orb/rgb").symlink_to(path / "rgb", target_is_directory=True)
    (path / "orb/rgb.txt").write_text("# ETH3D\n# timestamp path\n# RGB only\n" +
                                     (path / "rgb.txt").read_text())
    return frames, digest(calibration)


def git_snapshot(repo, commit, raw):
    actual = run_text(["git", "rev-parse", "HEAD"], repo)
    if actual != commit:
        raise ValueError(f"Repository revision {actual} differs from pin {commit}")
    patch = subprocess.check_output(["git", "diff", "--binary", "HEAD"], cwd=repo, timeout=30)
    (raw / "model.patch").write_bytes(patch)
    extras = run_text(["git", "ls-files", "--others", "--exclude-standard"], repo).splitlines()
    return dict(commit=actual, patch_sha256=digest(raw / "model.patch"),
                source_status=run_text(["git", "status", "--short"], repo),
                submodules=run_text(["git", "submodule", "status", "--recursive"], repo),
                untracked_source={name: digest(repo / name) for name in extras
                                  if (repo / name).is_file() and not (repo / name).is_symlink()})


def gpu_probe(python):
    return json.loads(run_text([str(python), "-c",
        "import json,torch; print(json.dumps(dict(torch=torch.__version__, "
        "cuda_build=torch.version.cuda, available=torch.cuda.is_available())))"]))


def build_command(model, config, trial, staged, frames, seed):
    repo = (HERE / config["repo"]).resolve()
    raw = trial / "raw"
    env = dict(OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4",
               MPLBACKEND="Agg", PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
    dependencies = {}
    if model == "ORB-SLAM3":
        import cv2
        from statistics import median
        image = cv2.imread(frames[0]["image"])
        if image is None:
            raise ValueError("Cannot decode first ORB input frame")
        fx, fy, cx, cy = map(float, (staged / "calibration.txt").read_text().split())
        height, width = image.shape[:2]
        stamp = [r["timestamp_s"] for r in frames]
        update = dict(zip(("Camera1.fx", "Camera1.fy", "Camera1.cx", "Camera1.cy"), (fx, fy, cx, cy)))
        update.update({"Camera.width": width, "Camera.height": height,
                       "Camera.fps": round(1 / median([b - a for a, b in zip(stamp, stamp[1:])]))})
        template = HERE.parent / "ok-s/work/desk_3_orb.yaml"
        camera = raw / "camera.yaml"
        lines = []
        for line in template.read_text().splitlines():
            name = line.partition(":")[0]
            lines.append(f"{name}: {update[name]}" if name in update else line)
        camera.write_text("\n".join(lines) + "\n")
        binary, vocabulary = repo / "Examples/Monocular/mono_tum", repo / "Vocabulary/ORBvoc.txt"
        dependencies.update({str(p): digest(p) for p in (binary, vocabulary, camera)})
        env.update(ORB_SLAM3_LOG_DIAGNOSTICS="1", ORB_SLAM3_DISABLE_VIEWER="1")
        return [str(binary), str(vocabulary), str(camera), str(staged / "orb")], env, dependencies
    python = (HERE / config["python"]).absolute()
    env.update(PYTHONHASHSEED=str(seed))
    if model == "MASt3R-SLAM":
        config_path = repo / "config/eth3d.yaml"
        (raw / "config").symlink_to(config_path.parent, target_is_directory=True)
        checkpoints = repo / "checkpoints"
        (raw / "checkpoints").symlink_to(checkpoints.resolve(strict=True), target_is_directory=True)
        dependencies.update({str(p): digest(p) for p in (config_path, *sorted(
            p for p in checkpoints.iterdir() if p.suffix in {".pth", ".pkl"}),
            *sorted(config_path.parent.glob("*.yaml")))})
        env.update(MAST3R_IMAGE_SIZE=str(config["image_size"]), PYTHONPATH=str(repo),
                   LD_LIBRARY_PATH=str(HERE.parent / "ok-s/work/mast-native-gl-libs"))
        return [str(python), str(HERE / "seeded_entry.py"), str(seed), str(repo / "main.py"),
                "--dataset", str(staged), "--config", str(config_path), "--save-as", str(raw),
                "--no-viz", "--trajectory-only", "--keyframe-capacity",
                str(config["keyframe_capacity"])], env, dependencies
    env["PYTHONPATH"] = str(repo)
    for name, revision in config["source_dependencies"].items():
        dependency = repo.parent / name
        if (run_text(["git", "rev-parse", "HEAD"], dependency) != revision
                or run_text(["git", "status", "--porcelain"], dependency)):
            raise ValueError(f"Dependency checkout differs from the clean pin: {dependency}")
    for key in ("checkpoint", "retrieval_checkpoint", "dinov2_checkpoint"):
        checkpoint = Path(config[key]).expanduser().resolve(strict=True)
        actual = digest(checkpoint)
        if actual != config[f"{key}_sha256"]:
            raise ValueError(f"Checkpoint digest differs from manifest: {checkpoint}")
        dependencies[str(checkpoint)] = actual
        config[key] = str(checkpoint)
    adapter = HERE / "vggt_runner.py"
    dependencies[str(adapter)] = digest(adapter)
    return [str(python), str(adapter), str(trial)], env, dependencies


def monitor_gpu(stop, raw, start):
    with (raw / "gpu.csv").open("w", buffering=1) as stream:
        stream.write("elapsed_s,gpu_index,memory_used_mib\n")
        while not stop.is_set():
            try:
                rows = run_text(["nvidia-smi", "--query-gpu=index,memory.used",
                                 "--format=csv,noheader,nounits"]).splitlines()
            except (OSError, subprocess.SubprocessError):
                return
            elapsed = time.monotonic() - start
            for row in rows:
                stream.write(f"{elapsed:.6f},{row}\n")
            stop.wait(1.0)


def execute(command, env, raw, timeout, monitor):
    start = time.monotonic()
    stop = threading.Event()
    watcher = threading.Thread(target=monitor_gpu, args=(stop, raw, start), daemon=True)
    if monitor:
        watcher.start()
    timed_out = False
    try:
        with (raw / "run.log").open("w") as stream:
            process = subprocess.Popen(command, cwd=raw, env={**os.environ, **env},
                                       stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                code = process.wait()
    finally:
        stop.set()
        if monitor:
            watcher.join()
    gpu = raw / "gpu.csv"
    samples = [int(row.rsplit(",", 1)[-1]) for row in gpu.read_text().splitlines()[1:]
               if row.rsplit(",", 1)[-1].strip().isdigit()] if gpu.exists() else []
    reason = ("timeout" if timed_out else "ok" if code == 0 else
              "oom" if re.search(r"CUDA out of memory|torch\.OutOfMemoryError",
                                 (raw / "run.log").read_text(errors="replace")) else "nonzero_exit")
    return dict(execution_status=reason, returncode=code, elapsed_s=time.monotonic() - start,
                sampled_peak_board_mib=max(samples, default=None))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=("ORB-SLAM3", "MASt3R-SLAM", "VGGT-SLAM"))
    parser.add_argument("sequence", help="sequence directory name under --data")
    parser.add_argument("--output", type=Path, required=True, help="fresh trial directory")
    parser.add_argument("--settings", type=Path, default=HERE / "configs/runners.json")
    parser.add_argument("--data", type=Path, default=HERE.parent / "ok-s/work/eth3d")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--pilot", type=Path, help="validated short trial for a full VGGT-SLAM run")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", args.sequence):
        parser.error("Sequence must be a single dataset directory name")
    trial = args.output.resolve()
    trial.mkdir(parents=True, exist_ok=False)
    raw = trial / "raw"
    raw.mkdir()
    staged = trial / "input/eth3d" / args.sequence
    config = json.loads(args.settings.read_text())[args.model]
    metadata = dict(schema_version=1, model=args.model, sequence=args.sequence, settings=config,
                    requested_seed=args.seed, seed_policy={
                        "ORB-SLAM3": "seed not applied by existing binary",
                        "MASt3R-SLAM": "Python, NumPy and torch seeded in parent; child and CUDA repeatability unverified",
                        "VGGT-SLAM": "Python, NumPy and torch seeded; CUDA repeatability unverified",
                    }[args.model], host=platform.platform(), status="preparing",
                    signals={name: "unavailable until artifacts are validated" for name in SIGNALS})
    try:
        frames, calibration = stage_input((args.data / args.sequence).resolve(), staged, args.start, args.count)
        json_lines(trial / "input.jsonl", frames)
        metadata.update(input_frames=len(frames), input_sha256=digest(trial / "input.jsonl"),
                        calibration_sha256=calibration, status="prepared")
        if not args.prepare_only:
            if config["requires_cuda"]:
                # Probe the existing CUDA runtime as well as the model runtime. This gives
                # an actionable GPU diagnosis even before the isolated model env is populated.
                probe = gpu_probe(HERE.parent / "ok-s/work/vggt-env/bin/python")
                metadata["gpu_preflight"] = probe
                if not probe["available"]:
                    raise RuntimeError("CUDA unavailable in this session")
                probe = gpu_probe((HERE / config["python"]).absolute())
                metadata["model_cuda"] = probe
                if not probe["available"]:
                    raise RuntimeError("CUDA unavailable in model environment")
            metadata["repository"] = git_snapshot((HERE / config["repo"]).resolve(), config["commit"], raw)
            command, env, dependencies = build_command(args.model, config, trial, staged, frames, args.seed)
            if "python" in config:
                (raw / "python-packages.txt").write_text(run_text([
                    str((HERE / config["python"]).absolute()), "-c",
                    "from importlib.metadata import distributions; "
                    "print('\\n'.join(sorted(d.metadata['Name']+'=='+d.version for d in distributions())))"
                ]) + "\n")
            if args.model == "VGGT-SLAM" and args.start == 0 and args.count is None:
                if args.pilot is None:
                    raise ValueError("A completed, qualified pilot is required for a full VGGT-SLAM run")
                from qualify import pilot_evidence
                pilot = pilot_evidence(args.pilot)
                qualified = json.loads((args.pilot / "qualification.json").read_text())
                if not qualified.get("evaluation") or not Path(qualified["evaluation"]).is_file():
                    raise ValueError("Pilot evaluation must be completed before development runs")
                if (pilot["settings"] != config or pilot["artifact_digests"] != dependencies
                        or pilot["commit"] != metadata["repository"]["commit"]):
                    raise ValueError("Full-run settings, revision or weights differ from the pilot")
                metadata["qualified_pilot"] = pilot["pilot"]
            metadata.update(command=command, controlled_environment=env, artifact_digests=dependencies,
                            status="running")
            json_file(trial / "manifest.json", metadata)
            result = execute(command, env, raw, config["timeout_s"], config["requires_cuda"])
            metadata.update(result, status="executed" if result["execution_status"] == "ok" else "failed")
            if metadata["status"] == "executed":
                from trial_import import standardize
                metadata["signals"] = standardize(trial, args.model, args.sequence, frames)
                metadata["status"] = "validated_artifacts"
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        metadata.update(status="blocked" if metadata["status"] == "prepared" else "failed",
                        error=str(error))
    finally:
        json_file(trial / "manifest.json", metadata)
    print(f"{trial}: {metadata['status']} {metadata.get('error', '')}")
    return 0 if metadata["status"] in {"prepared", "validated_artifacts"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
