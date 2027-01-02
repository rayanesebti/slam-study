"""Describe fixed-setting execution repeats, including unsupported geometry."""

from collections import Counter
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
REPEATS = ROOT / "final_gpu/runs/brightness-repeat"
SCREEN = ROOT / "final_gpu/runs/screening"
REPORTS = ROOT / "final_gpu/reports"


def summary(values):
    return dict(n=len(values), median=median(values), min=min(values), max=max(values)) if values else dict(n=0)


def span(rows, key):
    return summary([row[key] for row in rows if row[key] is not None])


def describe_trial(path):
    data = json.loads((path / "manifest.json").read_text())
    row = dict(id=str(path.relative_to(ROOT)), status=data["status"], seed=data["requested_seed"])
    cohort = "brightness-repeat" if REPEATS in path.parents else ""
    report = REPORTS / cohort / path.parent.name / path.name / "report.json"
    if data["status"] != "validated_artifacts" or not report.is_file():
        return row
    model = json.loads(report.read_text())
    coverage = model["coverage"]
    scores = [entry["global"]["position_ape_m"]["rmse"] for entry in model["maps"].values()]
    row.update(matched=coverage["exported_gt_evaluable_inputs"], first_tracking_s=coverage["first_tracking_time_s"],
               states=coverage["tracker_states"], per_map_ape_m=scores,
               single_map_ape_m=scores[0] if len(scores) == 1 else None,
               evidence=model["evidence_labels"], runtime_s=model["elapsed_s"],
               sampled_peak_mib=model["sampled_peak_board_mib"])
    return row


def main():
    plan = json.loads((ROOT / "gpu_mission/repeat_plan.json").read_text())
    cells = []
    for seq in plan["sequences"]:
        for model in plan["models"]:
            trials = [SCREEN / seq / model, *sorted((REPEATS / seq).glob(model+"-attempt-*"))]
            attempts = [describe_trial(path) for path in trials if (path / "manifest.json").is_file()]
            valid = [row for row in attempts if "matched" in row]
            cells.append(dict(sequence=seq, model=model, planned_attempts=5, attempts=attempts,
                              valid=len(valid), matched=span(valid, "matched"),
                              positive_matched=sum(row["matched"] > 0 for row in valid),
                              first_tracking_s=span(valid, "first_tracking_s"),
                              single_map_ape_m=span(valid, "single_map_ape_m"),
                              tracked_label_attempts=dict(Counter(label for row in valid
                                                                  for label in row["evidence"])),
                              runtime_s=span(valid, "runtime_s"), sampled_peak_mib=span(valid, "sampled_peak_mib")))
    path = ROOT / "gpu_mission/BRIGHTNESS_REPEATABILITY.json"
    path.write_text(json.dumps(dict(seed_policy=plan["seed_policy"], cells=cells), indent=2)+"\n")
    for cell in cells:
        print(cell["sequence"], cell["model"], f'{cell["valid"]}/5 valid',
              f'{cell["positive_matched"]} GT-pose positive', cell["matched"])


if __name__ == "__main__":
    main()
