"""Associate independent input conditions with historical detection intervals."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from characterize import CONDITIONS
from evaluate import HERE, json_file, json_lines
from historical import SEQUENCES

PAIR_SIGNALS = {"linear_velocity_m_s", "angular_velocity_deg_s",
                "brightness_histogram_change_per_s", "parallax_median_deg", "track_survival"}


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def overlaps(a, b, c, d):
    return a < d and c < b


def describe(rows, config, start, end, *, include_end=False):
    """Use only observations wholly contained in the requested period."""
    selected = [r for r in rows if start <= r["time_s"] and
                (r["time_s"] < end or (include_end and r["time_s"] <= end))]
    result = {}
    for condition, signals in CONDITIONS.items():
        pair = any(signal in PAIR_SIGNALS for signal in signals)
        kept = [r for r in selected if (not pair or
                (r.get("delta_s") is not None and r["time_s"] - r["delta_s"] >= start - 1e-9))
                and r["conditions"][condition] is not None]
        positive = [r for r in kept if r["conditions"][condition]]
        supported = (len(kept) >= config["min_condition_samples"] and
                     len(kept) >= len(selected) * config["min_condition_support_fraction"])
        measurements = {}
        for signal in signals:
            values = [r[signal] for r in kept if r.get(signal) is not None]
            if values:
                measurements[signal] = dict(count=len(values), median=float(np.median(values)),
                                            p10=float(np.percentile(values, 10)),
                                            p90=float(np.percentile(values, 90)))
        result[condition] = dict(supported_frames=len(kept), positive_frames=len(positive),
                                 positive_fraction=len(positive) / len(kept) if kept else None,
                                 supported=supported,
                                 candidate=len(positive) >= len(kept) * config["min_condition_positive_fraction"]
                                 if supported else None, metrics=measurements,
                                 positive_example_frame_ids=[r["frame_id"] for r in positive[:3]])
    origin = rows[0]["timestamp_s"] - rows[0]["time_s"] if rows and "timestamp_s" in rows[0] else None
    return dict(start_s=start, end_s=end, start_timestamp_s=origin + start if origin is not None else None,
                end_timestamp_s=origin + end if origin is not None else None,
                input_frames=len(selected), conditions=result)


def assess_control_window(start, end, run_frames, map_products, intervals, config):
    if any(overlaps(start, end, r["start_s"], r["end_s"]) for r in intervals):
        return None
    selected = [row for row in run_frames if start <= row["time_s"] < end]
    if not selected or any(row["tracker_state"] != "tracking" for row in selected):
        return None
    for map_id, views in map_products.items():
        samples = [r for r in views["global"] if start <= r["time_s"] < end
                   and r["position_ape_m"] is not None and r["orientation_ape_deg"] is not None]
        if len(samples) < config["min_control_final_poses"]:
            continue
        if len({r["support_segment"] for r in samples}) != 1:
            continue
        times = [r["time_s"] for r in samples]
        if np.diff([start, *times, end]).max() > config["max_control_pose_gap_s"]:
            continue
        reference_count = sum(start <= row["time_s"] < end and row["position_ape_m"] is not None
                              for row in views["reference"])
        return dict(map_id=map_id, tracking_inputs=len(selected), global_final_pose_samples=len(samples),
                    reference_final_pose_samples=reference_count)
    return None


def control_examples(rows, run_frames, map_products, intervals, config):
    width = config["comparison_window_s"]
    counts = Counter()
    examples = {condition: [] for condition in CONDITIONS}
    evaluable_count = 0
    for start in np.arange(0, rows[-1]["time_s"] - width + 1e-9, width):
        end = float(start + width)
        start = float(start)
        support = assess_control_window(start, end, run_frames, map_products, intervals, config)
        if support is None:
            continue
        evaluable_count += 1
        window = describe(rows, config, start, end)
        for condition, evidence in window["conditions"].items():
            if evidence["candidate"]:
                counts[condition] += 1
                if len(examples[condition]) < config["max_control_examples"]:
                    examples[condition].append(dict(start_s=start, end_s=end,
                                                    onset_timestamp_s=rows[0]["timestamp_s"] + start,
                                                    **support, condition_evidence=evidence))
    return dict(evaluable_windows=evaluable_count, positive_window_counts=dict(counts), examples=examples)


def associate_record(record, rows, intervals, config):
    start, end = record["start_s"], record["end_s"]
    context = max(0., start - config["pre_onset_s"])
    before = describe(rows, config, context, start)
    during = describe(rows, config, start, end, include_end=True)
    return dict(**record, pre_onset=before, during=during,
                pre_onset_other_interval_ids=[
                    other["interval_id"] for other in intervals
                    if other["interval_id"] != record.get("interval_id")
                    and overlaps(context, start, other["start_s"], other["end_s"])],
                pre_onset_candidates=[key for key, value in before["conditions"].items()
                                      if value["candidate"]],
                during_candidates=[key for key, value in during["conditions"].items()
                                   if value["candidate"]])


def markdown(sequence, summary, runs):
    lines = [f"# {sequence} · sequence characterization and historical associations", "",
             "| Input condition proxy | Positive frames | Evaluable frames |",
             "|---|---:|---:|"]
    for key, value in summary["conditions"].items():
        lines.append(f"| {key} | {value['positive']} | {value['supported']} |")
    for model, associations, controls in runs:
        lines.extend(["", f"## {model}", "",
                      "| Temporal interval (s) | Evidence labels | Pre-onset candidates | During candidates |",
                      "|---|---|---|---|"])
        for row in associations:
            before = ", ".join(row["pre_onset_candidates"]) or "none supported at threshold"
            during = ", ".join(row["during_candidates"]) or "none supported at threshold"
            lines.append(f"| {row['start_s']:.3f}–{row['end_s']:.3f} | {', '.join(row['labels'])} | "
                         f"{before} | {during} |")
        lines.extend(["", f"{controls['evaluable_windows']} supported comparison windows without "
                      "overlapping detections.", "",
                      "| Condition | Positive comparison windows | Example intervals (s) |",
                      "|---|---:|---|"])
        for key, examples in controls["examples"].items():
            shown = ", ".join(f"{r['start_s']:.1f}–{r['end_s']:.1f}" for r in examples) or "—"
            lines.append(f"| {key} | {controls['positive_window_counts'].get(key, 0)} | {shown} |")
    lines.extend(["", "Conditions are proxy-based candidates. The JSONL reports include timing, "
                  "continuous measurements, positive fractions and support counts. Comparison "
                  "windows have tracker-state and final-pose support under the historical artifacts."])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", type=Path, default=HERE / "sequence_features")
    parser.add_argument("--evaluation", type=Path, default=HERE / "reports/historical")
    parser.add_argument("--output", type=Path, default=HERE / "reports/characterization")
    args = parser.parse_args()
    profile = json.loads((args.features / "profile.json").read_text())
    evaluation = json.loads((args.evaluation / "index.json").read_text())
    config = profile["config"]
    args.output.mkdir(parents=True, exist_ok=True)
    json_file(args.output / "profiles.json", dict(feature_profile_id=profile["profile_id"],
                                                  evaluation_profile_id=evaluation["profile_id"]))
    for name in SEQUENCES:
        feature_folder = args.features / name
        rows = read_lines(feature_folder / "frames.jsonl")
        summary = json.loads((feature_folder / "summary.json").read_text())
        if summary["profile_id"] != profile["profile_id"]:
            raise ValueError(f"Mixed characterization profiles for {name}")
        output = args.output / name
        output.mkdir(exist_ok=True)
        results = []
        for report in evaluation["runs"]:
            if report["sequence"] != name:
                continue
            run = args.evaluation / report["run_id"]
            run_frames = read_lines(run / "frames.jsonl")
            if (len(run_frames) != len(rows) or any(
                    a["frame_id"] != b["frame_id"] or abs(a["timestamp_s"] - b["timestamp_s"]) > 1e-8
                    for a, b in zip(run_frames, rows))):
                raise ValueError(f"Mismatched source clocks for {report['run_id']}")
            maps = {key: {view: read_lines(run / key / f"{view}_poses.jsonl")
                          for view in ("global", "reference")} for key in report["maps"]}
            intervals = read_lines(run / "intervals.jsonl")
            associated = [associate_record(record, rows, intervals, config) for record in intervals]
            directory = output / report["model"]
            directory.mkdir(exist_ok=True)
            json_lines(directory / "intervals.jsonl", associated)
            json_lines(directory / "evidence_context.jsonl", (
                associate_record(record, rows, intervals, config)
                for record in read_lines(run / "events.jsonl")))
            controls = control_examples(rows, run_frames, maps, intervals, config)
            json_file(directory / "comparison_windows.json", controls)
            results.append((report["model"], associated, controls))
        (output / "report.md").write_text(markdown(name, summary, results))
        print(f"{name}: associated {sum(len(r[1]) for r in results)} temporal intervals")


if __name__ == "__main__":
    main()
