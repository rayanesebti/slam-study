"""Report prespecified window outcomes without equating exports and recovery."""
from collections import Counter
import json
from pathlib import Path
import sys

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from trial_import import rows

SEQ="plant_scene_1_brightness_window_late_0p6"
MODELS=("ORB-SLAM3","MASt3R-SLAM","VGGT-SLAM")


def analyze():
    plan=json.loads((BASE/"final_gpu/data/eth3d"/SEQ/"intervention.json").read_text())
    origin=float(plan["frames"][0]["timestamp_token"])
    start,end=plan["parameters"]["window_s"]
    phases={}
    for f in plan["frames"]:
        t=float(f["timestamp_token"])-origin
        phases[f["adapter_frame_id"]]="pre" if t<start else "during" if t<end else "post"
    result={}
    for model in MODELS:
        records=[]
        signatures=[]
        for attempt in range(1,6):
            id=model if attempt==1 else f"{model}-attempt-{attempt}"
            cohort="screening" if attempt==1 else "targeted-recovery"
            trial=BASE/"final_gpu/runs"/cohort/SEQ/id
            report=BASE/"final_gpu/reports"
            report=(report if attempt==1 else report/cohort)/SEQ/id
            if not (report/"report.json").exists():
                continue
            data=json.loads((report/"report.json").read_text())
            manifest=json.loads((trial/"manifest.json").read_text())
            signatures.append((manifest["settings"],manifest["calibration_sha256"],
                [(r["frame_id"],r["timestamp_token"],r["sha256"]) for r in rows(trial/"input.jsonl")]))
            states={phase:Counter() for phase in ("pre","during","post")}
            for row in rows(trial/"frame_evidence.jsonl"):
                state=row.get("tracker_state")
                if state is not None:
                    states[phases[row["frame_id"]]][state]+=1
            supported={phase:set() for phase in states}
            for gauge in data["maps"]:
                for row in rows(report/gauge/"global_poses.jsonl"):
                    if row["position_ape_m"] is not None:
                        supported[phases[row["frame_id"]]].add(row["frame_id"])
            events=[r for r in rows(report/"events.jsonl") if r["label"] in {"F02","F03","F04","F05"}]
            records.append(dict(attempt=attempt, requested_seed=manifest["requested_seed"],
                                matched=data["coverage"]["exported_gt_evaluable_inputs"],
                                first_tracking_s=data["coverage"]["first_tracking_time_s"],
                                phases={phase:dict(tracker_states=dict(states[phase]) or None,
                                                   supported_geometry=len(p)) for phase,p in supported.items()},
                                operational_evidence=[{k:r.get(k) for k in ("label","start_s","end_s",
                                    "recovery_status","end_censored")} for r in events]))
        natural=BASE/"overnight-20261206/expanded/runs/plant_scene_1/seed-0"/model/"attempt-1/input.jsonl"
        natural_source={r["frame_id"]:(r["timestamp_token"],r["sha256"]) for r in rows(natural)}
        if signatures and any((timestamp,sha)!=natural_source[frame]
                              for frame,timestamp,sha in signatures[0][2] if phases[frame]!="during"):
            raise ValueError(f"Natural suffix/prefix RGB mismatch: {model}")
        if any(s!=signatures[0] for s in signatures):
            raise ValueError(f"Repeated input or config mismatch for {model}")
        result[model]=records
    return dict(window_s=[start,end],trials=result,
                policy="Operational recovery requires a native tracker state. Supported post-attenuation geometry and "
                "exports are reported separately. The fixed request seed does not control ORB-SLAM3.")


if __name__=="__main__":
    print(json.dumps(analyze(),indent=2))
