"""Temporal unions of evidence records, with no inference of physical event identity."""


def group_events(events):
    groups = []
    for event in sorted(events, key=lambda row: (row["start_s"], row["end_s"])):
        start, end = event["start_s"], event["end_s"]
        # Intervals merely touching at a boundary can represent a state transition.
        if not groups or start >= groups[-1]["end_s"] - 1e-9:
            groups.append(dict(start_s=start, end_s=end, records=[]))
        group = groups[-1]
        group["end_s"] = max(group["end_s"], end)
        group["records"].append(event)
    result = []
    for group in groups:
        records = group.pop("records")
        labels = sorted({row["label"] for row in records})
        views = sorted({row.get("alignment", "state") for row in records})
        identifier = f"{records[0]['run_id']}__interval_{len(result) + 1:03d}"
        result.append(dict(**group, interval_id=identifier, labels=labels, views=views,
                           event_ids=[row["event_id"] for row in records],
                           onset_timestamp_s=min(row["onset_timestamp_s"] for row in records),
                           end_timestamp_s=max(row["end_timestamp_s"] for row in records),
                           duration_s=group["end_s"] - group["start_s"],
                           has_multiple_evidence_records=len(records) > 1))
    return result


def assess_capabilities(coverage, maps):
    """Report evaluation opportunities. Missing windows are distinct from no detections."""
    status = {}
    for map_id, details in maps.items():
        status[map_id] = {}
        for alignment in ("global", "reference"):
            summary = details[alignment]
            rules = summary["rule_supported_samples"]
            status[map_id][alignment] = {
                "position_and_orientation_ape": summary["position_ape_m"]["count"],
                "time_distance_and_consecutive_rpe": summary["rpe"],
                "alignment_unavailable_reason": summary["reason"],
                "window_support": summary["supported_window_count"],
                "failure_rule_input_samples": rules,
                "failure_rules_without_support": sorted(label for label, count in rules.items() if not count),
            }
    return dict(state_rules="F01–F04 supported by source-clock tracker states"
                if coverage["tracker_states"] is not None else "F01–F04 unavailable without tracker states",
                tracker_state_samples=coverage["input_frames"], final_maps=status,
                unsupported_for_every_run=["expected-output F03/F04", "online geometric F05–F14",
                                           "wall-clock initialization and recovery latency",
                                           "loop-closure causal attribution", "cross-map geometry"])
