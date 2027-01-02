"""Examine archived VGGT stages with CPU-only center and orientation metrics."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import rq
from scipy.spatial.transform import Rotation

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from evaluate import clean
from historical import sequence
from metrics import similarity, stats
from trial_import import rows

def projective_camera(matrix):
    matrix=matrix[:3]/matrix[-1,-1]
    center=np.linalg.solve(matrix[:,:3],-matrix[:,3])
    k,r=rq(matrix[:,:3])
    sign=np.where(np.diag(k)<0,-1.,1.)
    orientation=(sign[:,None]*r).T
    if np.linalg.det(orientation)<0:
        raise ValueError("Improper camera decomposition")
    return center,orientation

def score(positions,rotations,gt,fit):
    if fit is None:
        return None
    rotation=np.asarray(fit["rotation"])
    aligned=fit["scale"]*positions@rotation.T+fit["translation"]
    position_error=np.linalg.norm(aligned-gt[:,1:4],axis=1)
    target=Rotation.from_quat(gt[:,4:])
    rotation_error=np.degrees((target.inv()*Rotation.from_matrix(rotation@rotations)).magnitude())
    return dict(translation_m=stats(position_error),orientation_deg=stats(rotation_error))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",type=Path,required=True)
    parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--data",type=Path,required=True,help="Directory containing eth3d")
    args=parser.parse_args()
    config=json.loads((ROOT/"configs/provisional.json").read_text())
    report=json.loads(args.report.read_text())
    seq=sequence(args.data,report["sequence"],config)
    graph_fit=report["maps"]["graph"]["global"]["transform"]
    raw=args.trial/"raw"
    event_by_submap={r["submap_id"]:r for r in rows(raw/"events.jsonl")
                     if r["kind"]=="submap_complete"}
    online={(r["submap_id"],r["frame_id"]):r["pose"] for r in rows(raw/"online.jsonl")}
    stages=[]
    for path in sorted((raw/"mechanism").glob("submap-*.npz")):
        detail=json.loads(path.with_suffix(".json").read_text())
        with np.load(path,allow_pickle=False) as z:
            ids=z["source_frame_ids"]
            valid=seq["valid"][ids]
            node_index={v:i for i,v in enumerate(z["node_ids"])}
            indices=[node_index[detail["submap_id"]+i] for i in range(len(ids))]
            local_R=z["local_world_to_camera"][:,:,:3].transpose(0,2,1)
            local_t=-(local_R@z["local_world_to_camera"][:,:,3:]).squeeze(-1)
            views={"local":(local_t,local_R)}
            for name in ("registered","optimized"):
                poses=[]
                for homography,k in zip(z[name][indices],z["intrinsics"]):
                    projection=np.eye(4)
                    projection[:3,:3]=k
                    poses.append(projective_camera(projection@np.linalg.inv(homography)))
                views[name]=tuple(np.asarray(a) for a in zip(*poses))
            archived=np.asarray([online[detail["submap_id"],int(index)] for index in ids])
            optimized_xyz,optimized_R=views["optimized"]
            export_center_delta=np.linalg.norm(optimized_xyz-archived[:,:3],axis=1)
            export_rotation_delta=np.degrees((Rotation.from_quat(archived[:,3:]).inv()
                                  *Rotation.from_matrix(optimized_R)).magnitude())
            if not np.all(export_center_delta<1e-6) or not np.all(export_rotation_delta<1e-4):
                raise ValueError(f"Stage projection does not reproduce online poses in {path.name}")
            metrics={}
            for name,(xyz,rot) in views.items():
                gt=seq["gt"][ids[valid]]
                fit,reason=similarity(xyz[valid],gt[:,1:4],config)
                metrics[name]=dict(per_stage_fit=score(xyz[valid],rot[valid],gt,fit),fit_issue=reason,
                                   fixed_final_fit=score(xyz[valid],rot[valid],gt,graph_fit)
                                   if name!="local" and valid.any() else None)
            depth=z["depth"]
            confidence=z["depth_confidence"]
            stages.append(dict(submap=detail["submap_id"],source_ids=ids.tolist(),matched=int(valid.sum()),
                               cost_before=detail["pre_error"],cost_after=detail["post_error"],
                               loop_inputs=len(detail["loop_image_names"]),
                               loop_candidates=event_by_submap[detail["submap_id"]]["loop_constraints"],
                               export_center_delta_max=float(export_center_delta.max()),
                               export_rotation_delta_deg_max=float(export_rotation_delta.max()),
                               metrics=metrics,
                               sampled_depth_quantiles=np.quantile(depth[np.isfinite(depth)],[.1,.5,.9]),
                               sampled_confidence_quantiles=np.quantile(confidence[np.isfinite(confidence)],[.1,.5,.9])))
    if not stages:
        parser.error("No completed per-submap diagnostic artifacts")
    print(json.dumps(clean(dict(sequence=report["sequence"],submaps=stages,
        caution="Local fits use separate submap gauges. Fixed-fit staged APE uses the final run's Sim(3); it is retrospective. No causal inference from changes in fitted error alone.")),indent=2))

if __name__=="__main__":
    main()
