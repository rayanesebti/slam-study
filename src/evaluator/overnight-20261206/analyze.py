"""Summarize completed exploratory trials using sequence-clustered exposure denominators."""
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from inventory import workspace, root, write_json
sys.path.insert(0,str(root))
from associate import read_lines
from evaluate import clean
from calibration.review import match

reports=workspace/"expanded/reports"
models=("ORB-SLAM3","MASt3R-SLAM","VGGT-SLAM")

def union_length(spans):
    if not spans:
        return 0.
    sorted_spans=sorted(spans)
    start,end=sorted_spans[0]
    total=0.
    for a,b in sorted_spans[1:]:
        if a>end:
            total+=end-start
            start,end=a,b
        else:
            end=max(end,b)
    return total+end-start

def overlaps(start,end,row):
    return start<row["end_s"] and row["start_s"]<end

def window_records(windows, events, name, model, spans, first_tracking):
    records=[]
    for w in windows:
        start,end=w["start_s"],w["end_s"]
        for axis in ("geometric","operational"):
            geometric=axis=="geometric"
            active=[r for r in events if overlaps(start,end,r)
                    and ((r.get("map_id") is not None)==geometric)]
            supported=w[axis] in ("failure","non_failure")
            known=w[axis]!="unsupported"
            ids=set(w["supported_geometric_event_ids"]) if geometric else set(w["operational_event_ids"])
            bounded=[r for r in active if r["event_id"] in ids]
            onset={r["label"] for r in bounded if start<=r["start_s"]<end}
            left_active=any(r["start_s"]<start<r["end_s"] for r in bounded)
            failure_s=union_length([(max(start,r["start_s"]),min(end,r["end_s"])) for r in bounded])
            observed={}
            if geometric and supported:
                for map_id, views in w["eligible_maps"].items():
                    for view in views:
                        for label, pairs in spans.get(map_id,{}).get(view,{}).items():
                            threshold=any(start<=a<end or (a<end and start<b) for a,b in pairs)
                            if threshold:
                                observed[label]=True
            elif supported:
                if start == 0:
                    observed.update(F01=True,F02=True)
                if first_tracking is not None and end > first_tracking:
                    observed.update(F03=True,F04=True)
            records.append(dict(sequence=name,model=model,axis=axis,start_s=start,end_s=end,
                                eligible=supported,known=known,state=w[axis],
                                labels=sorted(set(r["label"] for r in bounded)),
                                rule_evaluable=sorted(observed),
                                onset=sorted(onset),at_risk=supported and not left_active,
                                failure_s=failure_s,conditions=w["conditions"]))
    return records

def summarize(rows):
    return dict(windows=len(rows), failures=sum(r["state"]=="failure" for r in rows),
                failure_s=sum(r["failure_s"] for r in rows),at_risk=sum(r["at_risk"] for r in rows),
                onsets=sum(r["at_risk"] and bool(r["onset"]) for r in rows))

def rate(n,d):
    return n/d if d else None

def risk(s):
    return rate(s["failures"],s["windows"])

def exposure_stats(records):
    output={}
    for axis in ("geometric","operational"):
        output[axis]={}
        for model in models:
            base=[r for r in records if r["axis"]==axis and r["model"]==model]
            if not base:
                continue
            output[axis][model]={}
            for key in base[0]["conditions"]:
                observed=[r for r in base if r["conditions"][key]["supported"]]
                sides={status:[r for r in observed if r["conditions"][key]["candidate"]==status and r["eligible"]]
                       for status in (True,False)}
                yes,no=map(summarize,(sides[True],sides[False]))
                seqs=sorted({r["sequence"] for r in sides[True]}&{r["sequence"] for r in sides[False]})
                by_seq={}
                for name in seqs:
                    y,n=[summarize([r for r in side if r["sequence"]==name])
                         for side in (sides[True],sides[False])]
                    by_seq[name]=dict(exposed=y,unexposed=n,difference=risk(y)-risk(n))
                effect=list(v["difference"] for v in by_seq.values())
                interval=None
                if len(effect)>=5:
                    # Sequence is the resampling unit. All windows in the same sequence remain together.
                    rng=np.random.default_rng(20261206)
                    estimates=rng.choice(effect,(5000,len(effect)),replace=True).mean(axis=1)
                    interval=np.quantile(estimates,[.025,.975]).tolist()
                label_risks={}
                for label in sorted({l for side in sides.values() for r in side for l in r["rule_evaluable"]}):
                    label_risks[label]={}
                    for status, side in sides.items():
                        eligible=[r for r in side if label in r["rule_evaluable"]]
                        positive=sum(label in r["labels"] for r in eligible)
                        label_risks[label]["exposed" if status else "unexposed"]=dict(
                            eligible=len(eligible),detections=positive,risk=rate(positive,len(eligible)))
                ry,rn=risk(yes),risk(no)
                output[axis][model][key]=dict(
                    condition_observable_windows=len(observed),condition_positive_windows=sum(
                        r["conditions"][key]["candidate"] is True for r in observed),
                    unsupported_windows=sum(not r["eligible"] for r in observed),
                    exposure_fraction=rate(sum(r["conditions"][key]["candidate"] is True for r in observed),len(observed)),
                    exposed=yes,unexposed=no,p_failure_exposed=ry,p_failure_unexposed=rn,
                    p_onset_exposed=rate(yes["onsets"],yes["at_risk"]),
                    p_onset_unexposed=rate(no["onsets"],no["at_risk"]),
                    relative_risk=ry/rn if ry is not None and rn and min(yes["windows"],no["windows"])>=10 else None,
                    paired_sequences=len(seqs),sequence_mean_risk_difference=float(np.mean(effect)) if effect else None,
                    exploratory_cluster_interval_95=interval,by_sequence=by_seq,rule_risk=label_risks)
    return output

def plots(output, records, run_rows, risks):
    if not run_rows:
        return
    geom=risks["geometric"]
    keys=sorted({k for values in geom.values() for k in values})
    fig,ax=plt.subplots(figsize=(11,4),layout="constrained")
    if keys:
        matrix=[[geom.get(model,{}).get(key,{}).get("sequence_mean_risk_difference") for key in keys]
                for model in models]
        plot=ax.imshow(np.array(matrix,dtype=float),cmap="coolwarm",vmin=-1,vmax=1,aspect="auto")
        ax.set(xticks=range(len(keys)),xticklabels=keys,yticks=range(len(models)),yticklabels=models,
               title="Geometric failure-window risk difference, equal-sequence mean")
        ax.tick_params(axis="x",rotation=60)
        fig.colorbar(plot,ax=ax,label="Exposed − unexposed")
    fig.savefig(output/"condition_risk.png",dpi=160)
    plt.close(fig)
    fig,axs=plt.subplots(2,2,figsize=(11,7),layout="constrained")
    names=sorted({r["sequence"] for r in run_rows if r["seed"]==0})
    for model in models:
        rows=[r for r in run_rows if r["model"]==model and r["seed"]==0]
        axs[0,0].scatter([r["duration_s"] for r in rows],[r["union_s"] for r in rows],label=model)
        axs[0,1].scatter([names.index(r["sequence"]) for r in rows],[r["median_position_rmse_m"] if r["median_position_rmse_m"] is not None else np.nan for r in rows],label=model)
        axs[1,0].scatter([names.index(r["sequence"]) for r in rows],[r["observed_recovery_median_s"] if r["observed_recovery_median_s"] is not None else np.nan for r in rows],label=model)
        axs[1,1].scatter([r["reference_evidence"] for r in rows],[r["stricter_gap_evidence"] for r in rows],label=model)
    axs[0,0].set(xlabel="Input duration (s)",ylabel="Temporal union of evidence (s)")
    axs[0,1].set(ylabel="Median evaluable per-map position RMSE (m)")
    axs[1,0].set(ylabel="Median observed recovery after onset (s)")
    axs[1,1].set(xlabel="Reference evidence rows",ylabel="Evidence rows at 0.25 s gap cap")
    for ax in (axs[0,1],axs[1,0]):
        ax.set(xticks=range(len(names)),xticklabels=names)
        ax.tick_params(axis="x",rotation=45)
    axs[0,0].legend(fontsize=8)
    fig.savefig(output/"robustness.png",dpi=160)
    plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(12,6),layout="constrained",sharex="row")
    for j,model in enumerate(models):
        eligible=[r for r in records if r["eligible"] and r["model"]==model and r["axis"]=="geometric"]
        for i,(condition,signal,label) in enumerate([
                ("low_brightness","brightness_mean","Median normalized brightness"),
                ("fast_rotation","angular_velocity_deg_s","Median angular speed (°/s)")]):
            for name in sorted({r["sequence"] for r in eligible}):
                points=[(r["conditions"][condition]["metrics"][signal]["median"],r["failure_s"])
                        for r in eligible if r["sequence"]==name and signal in r["conditions"][condition]["metrics"]]
                if points:
                    axes[i,j].scatter(*zip(*points),alpha=.5,s=10,label=name)
            axes[i,j].set(xlabel=label,ylabel="Failure evidence union (s)" if j==0 else "",
                          title=model if i==0 else "")
    if axes[0,2].get_legend_handles_labels()[0]:
        axes[0,2].legend(fontsize=6)
    fig.savefig(output/"continuous_conditions.png",dpi=160)
    plt.close(fig)

def stability(folder, events):
    cache={}
    result=Counter()
    for event in events:
        label="F03" if event["label"]=="F03/F04" else event["label"]
        directions=[]
        for direction in ("stricter","permissive"):
            key=f"{label}_{direction}"
            if key not in cache:
                cache[key]=read_lines(folder/"sensitivity"/f"{key}.jsonl")
            directions.append(match(event,cache[key]))
        if not all(m and m[0]["iou"]>=.5 for m in directions):
            result["label_sensitive"]+=1
            continue
        timing=all(len(m)==1 and abs(m[0]["onset_delta_s"])<=.5 and abs(m[0]["duration_delta_s"])<=1
                   and not m[0]["recovery_status_changed"] and
                   (m[0]["recovery_delta_s"] is None or abs(m[0]["recovery_delta_s"])<=.5)
                   for m in directions)
        result["stable_label_and_timing" if timing else "stable_label_timing_sensitive"]+=1
    return dict(result)


def integrated_error(folder, maps):
    result={}
    for map_id in maps:
        table=folder/map_id
        for view in ("global","reference"):
            points={p["frame_id"]:p["position_ape_m"] for p in read_lines(table/f"{view}_poses.jsonl")}
            area=duration=0.
            for pair in read_lines(table/f"{view}_pairs.jsonl"):
                if pair["family"]!="consecutive":
                    continue
                a,b=points[pair["start_frame"]],points[pair["end_frame"]]
                if a is not None and b is not None:
                    area+=(a+b)*.5*pair["delta_s"]
                    duration+=pair["delta_s"]
            result.setdefault(map_id,{})[view]=dict(position_ape_m_s=area if duration else None,
                                                   measured_interval_s=duration)
    return result


def main():
    output=workspace/"scientific-analysis"
    output.mkdir(exist_ok=True)
    run_rows,records=[],[]
    for marker in sorted(reports.glob("*/*/*/complete.json")):
        folder=marker.parent
        report=json.loads((folder/"report.json").read_text())
        name,model=report["sequence"],report["model"]
        seed=int(folder.parent.name.split("-")[-1])
        frames=read_lines(folder/"frames.jsonl")
        events=read_lines(folder/"events.jsonl")
        intervals=read_lines(folder/"intervals.jsonl")
        sensitivities=json.loads((folder/"sensitivity_summary.json").read_text())
        maps=report["maps"]
        pos=[v["global"]["position_ape_m"]["rmse"] for v in maps.values() if v["global"]["position_ape_m"]["rmse"] is not None]
        rec=[r["recovery_s"]-r["start_s"] for r in events if r["recovery_s"] is not None]
        run_rows.append(dict(sequence=name,model=model,seed=seed,duration_s=frames[-1]["time_s"],
                             union_s=union_length([(r["start_s"],r["end_s"]) for r in intervals]),
                             reference_evidence=len(events),
                             stricter_gap_evidence=sum(sensitivities["gap_025"]["labels"].values()),
                             observed_recovery_median_s=float(np.median(rec)) if rec else None,
                             initialization_s=report["coverage"]["first_tracking_time_s"],
                             position_rmse_per_map_m={k:v["global"]["position_ape_m"]["rmse"] for k,v in maps.items()},
                             median_position_rmse_m=float(np.median(pos)) if pos else None,
                             integrated_position_error=integrated_error(folder,maps),
                             sensitivity_stability=stability(folder,events),
                             map_count=len(maps),labels=dict(Counter(r["label"] for r in events)),
                             coverage=report["coverage"],wall_s=report["elapsed_s"],gpu_mib=report["sampled_peak_board_mib"]))
        if seed==0:
            records.extend(window_records(read_lines(folder/"comparison_windows.jsonl"),events,name,model,
                                          json.loads((folder/"rule_support.json").read_text()),
                                          report["coverage"]["first_tracking_time_s"]))
    risks=exposure_stats(records)
    by_tile=defaultdict(dict)
    for row in records:
        if row["eligible"]:
            by_tile[row["sequence"],row["axis"],row["start_s"]][row["model"]]=row
    shared=[dict(sequence=s,axis=a,start_s=t,eligible_models=sorted(g),
                 failures={m: r["labels"] for m,r in g.items() if r["state"]=="failure"})
            for (s,a,t),g in by_tile.items() if len(g)>=2]
    write_json(output/"condition_risk.json",clean(risks))
    write_json(output/"run_summaries.json",clean(run_rows))
    write_json(output/"shared_windows.json",clean(shared))
    with (output/"window_evidence.jsonl").open("w") as handle:
        for row in records:
            handle.write(json.dumps(clean(row))+"\n")
    plots(output,records,run_rows,risks)
    repeated=defaultdict(list)
    for r in run_rows:
        repeated[r["sequence"],r["model"]].append(r)
    all_five=[dict(sequence=s, model=m,seeds=sorted(x["seed"] for x in g),
                  attempts=[dict(seed=x["seed"],position_rmse_per_map_m=x["position_rmse_per_map_m"],
                                 operational_states=x["coverage"]["tracker_states"],
                                 initialization_s=x["initialization_s"],labels=x["labels"],
                                 observed_recovery_median_s=x["observed_recovery_median_s"],
                                 elapsed_s=x["wall_s"],sampled_peak_board_mib=x["gpu_mib"])
                            for x in sorted(g,key=lambda v:v["seed"])],
                  map_counts=[x["map_count"] for x in sorted(g,key=lambda v:v["seed"])],
                  eval_maps_rmse_range_m=[min(p),max(p)] if (p:=[x["median_position_rmse_m"] for x in g
                  if x["median_position_rmse_m"] is not None]) else None,
                  coverage=[x["coverage"]["exported_gt_evaluable_inputs"] for x in sorted(g,key=lambda v:v["seed"])],
                  union_s=[x["union_s"] for x in sorted(g,key=lambda v:v["seed"])])
              for (s,m),g in repeated.items() if len({r["seed"] for r in g})==5]
    write_json(output/"repeatability.json",all_five)
    print("Analyzed",len(run_rows),"runs with",len(records),"seed-zero window/channel observations and",
          len(all_five),"complete five-attempt groups")

if __name__=="__main__":
    main()
