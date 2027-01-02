"""Recover the observed and derivable gates from pinned ORB initialization logs."""

from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

GATES = ("nonfinite", "depth_first", "depth_second", "reprojection_first",
         "reprojection_second", "accepted", "accepted_non_infinite", "parallax_deg")


def parse(path):
    frames, attempts = [], []
    for line in path.read_text().splitlines():
        kind, *fields = line.split(",")
        if kind == "ORB_INIT_FRAME":
            stamp, ready, features, *cells = map(float, fields)
            frames.append(dict(timestamp=stamp, ready=bool(ready), features=int(features),
                               occupied_cells=sum(c > 0 for c in cells)))
        elif kind == "ORB_INIT_MATCHES":
            attempts.append(dict(timestamp=frames[-1]["timestamp"], matches=int(fields[0]), checks=[]))
        elif kind == "ORB_HF":
            sh, sf, ratio, h, f = map(float, fields)
            attempts[-1].update(model="H" if ratio > 0.50 else "F", scores=[sh, sf],
                                ratio=ratio, inliers=[int(h), int(f)])
        elif kind == "ORB_CHECK_RT":
            checks = dict(zip(GATES, (int(float(x)) for x in fields[:-1])))
            checks["parallax_deg"] = float(fields[-1])
            attempts[-1]["checks"].append(checks)
        elif kind == "ORB_F_POSE_CANDIDATES":
            good = [int(x) for x in fields[:4]]
            angles = [float(x) for x in fields[4:]]
            best = max(good)
            winner = good.index(best)
            threshold = max(int(.9 * attempts[-1]["inliers"][1]), 50)
            failures = []
            if best < threshold:
                failures.append("minimum_good")
            if sum(value > .7 * best for value in good) > 1:
                failures.append("ambiguous_candidate")
            if angles[winner] <= 1:
                failures.append("winner_parallax")
            attempts[-1].update(good=good, angles_deg=angles, minimum_good=threshold,
                                winner=winner, failed_conditions=failures)
            counts=attempts[-1]["checks"]
            if counts and ([row["accepted"] for row in counts]!=good
                           or any(sum(row[k] for k in GATES[:6])!=attempts[-1]["inliers"][1] for row in counts)):
                raise ValueError("Inconsistent CheckRT counts")
        elif kind == "ORB_H_POSE_CANDIDATE":
            index, accepted, parallax = fields
            attempts[-1].setdefault("homography_candidates",[]).append(
                dict(index=int(index), accepted=int(accepted), parallax_deg=float(parallax)))
        elif kind == "ORB_INIT_ACCEPT":
            attempts[-1].update(accepted_matches=int(fields[0]), translation_t21=list(map(float, fields[1].split())))
    return frames, attempts


def summary(frames, attempts):
    return dict(frames=len(frames), median_features=median(f["features"] for f in frames),
                median_occupied_cells=median(f["occupied_cells"] for f in frames),
                attempts=len(attempts), below100=sum(a["matches"]<100 for a in attempts),
                model_counts=dict(Counter(a.get("model","unavailable") for a in attempts if a["matches"]>=100)),
                failed_F_conditions=dict(Counter(c for a in attempts for c in a.get("failed_conditions",[]))),
                accepted=[a for a in attempts if "accepted_matches" in a])


def main():
    items = {str(Path(arg).parent.parent): parse(Path(arg)) for arg in sys.argv[1:]}
    cutoff = min(frames[-1]["timestamp"] for frames,_ in items.values())
    result = {}
    for name,(frames,attempts) in items.items():
        prefix=[row for row in frames if row["timestamp"]<=cutoff]
        comparable=[row for row in attempts if row["timestamp"]<=cutoff]
        result[name]=dict(full=summary(frames,attempts), common_prefix=summary(prefix,comparable),
                          attempts=attempts, frame_evidence=frames)
    print(json.dumps(dict(common_prefix_end_timestamp_s=cutoff, trials=result,
                          caveat="CheckRT counts apply in gate order and only to model inliers. "
                                 "Near-infinite points can bypass the depth tests. F conditions can overlap; "
                                 "the native parallax condition is reached only if the first two native gates pass."),indent=2))


if __name__=="__main__":
    main()
