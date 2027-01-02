"""Summarize validated controlled trials without treating pose presence as accuracy."""
from itertools import combinations
import json
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from evaluate import clean, common_support
from trial_import import rows

output=root/"final_gpu/reports"
expanded=root/"overnight-20261206/expanded"

def map_poses(report, folder):
    return {map_id:[p for p in rows(folder/map_id/"global_poses.jsonl")
                   if p["position_ape_m"] is not None] for map_id in report["maps"]}

def paired_parent(name, intervention, variant_poses, variant_report):
    parent=intervention["source_sequence"]
    parent_dir=expanded/"reports"/parent/"seed-0"/name
    parent_report=json.loads((parent_dir/"report.json").read_text())
    id_map={r["adapter_frame_id"]:r for r in intervention["frames"]}
    original={}
    for map_id,poses in variant_poses.items():
        original[map_id]=[]
        for pose in poses:
            frame=id_map[pose["frame_id"]]
            assert float(frame["timestamp_token"])==pose["timestamp_s"]
            original[map_id].append({**pose, "frame_id":frame["original_frame_id"]})
    parent_poses=map_poses(parent_report,parent_dir)
    stamps={p["frame_id"]:p["timestamp_s"] for points in parent_poses.values() for p in points}
    for poses in original.values():
        assert all(pose["frame_id"] not in stamps or stamps[pose["frame_id"]]==pose["timestamp_s"] for pose in poses)
    match=common_support(variant_report["sequence"],[parent_poses,original],["natural","perturbation"])
    match["parent_matched"]=parent_report["coverage"]["exported_gt_evaluable_inputs"]
    match["variant_matched"]=variant_report["coverage"]["exported_gt_evaluable_inputs"]
    return match

summary=[]
for folder in sorted(root.glob("final_gpu/runs/screening/*")):
    signatures={}
    models={}
    for trial in sorted(folder.iterdir()):
        path=trial/"manifest.json"
        if not path.is_file():
            continue
        manifest=json.loads(path.read_text())
        if manifest["status"]!="validated_artifacts":
            continue
        report=output/folder.name/trial.name/"report.json"
        if not report.is_file():
            continue
        r=json.loads(report.read_text())
        model=r["model"]
        signatures[model]=[(x["frame_id"],x["timestamp_token"],x["sha256"]) for x in rows(trial/"input.jsonl")]
        signatures[model+"_calibration"]=manifest["calibration_sha256"]
        models[model]=(r,report.parent)
    if len(set(signatures[k+"_calibration"] for k in models))>1:
        raise ValueError(f"Mismatched calibration {folder}")
    if models:
        assert all(signatures[k]==signatures[next(iter(models))] for k in models)
    poses={}
    data={}
    metadata=root/"final_gpu/data/eth3d"/folder.name/"intervention.json"
    intervention=json.loads(metadata.read_text())
    for name,(r,report_path) in models.items():
        poses[name]=map_poses(r,report_path)
        data[name]=dict(coverage=r["coverage"],execution_s=r["elapsed_s"],
                        peak_vram_mib=r["sampled_peak_board_mib"],evidence_counts=r["evidence_labels"],
                        estimates={k:dict(global_ape_m=v["global"]["position_ape_m"],
                                          reference_ape_m=v["reference"]["position_ape_m"],
                                          global_angle_deg=v["global"]["orientation_ape_deg"])
                                   for k,v in r["maps"].items()},
                        source=str(report_path.relative_to(root)),
                        paired_parent=paired_parent(name,intervention,poses[name],r))
    comparisons=[]
    for group in [*combinations(models,2), *([tuple(models)] if len(models)==3 else [])]:
        comparisons.append(common_support(folder.name,[poses[k] for k in group],list(group)))
    summary.append(dict(sequence=folder.name,models=data,comparisons=comparisons,
                        intervention={k:intervention[k] for k in ("source_sequence","kind","level",
                                                                    "retention","median_interval_s")}))
path=root/"gpu_mission/CONTROLLED_COMPARISONS.json"
path.write_text(json.dumps(clean(summary),indent=2)+"\n")
for row in summary:
    print(row["sequence"]," ".join(f"{name} matched={data['coverage']['exported_gt_evaluable_inputs']} "+
            " ".join(f"{mid}={v['global_ape_m']['rmse']:.4f}m" for mid,v in data["estimates"].items()
                     if v["global_ape_m"]["rmse"] is not None)
            for name,data in row["models"].items()),
          "exact common",[(list(c["maps_by_model"]),c["common_count"]) for c in row["comparisons"]])
