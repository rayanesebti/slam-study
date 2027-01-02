# How to read the benchmark

[Paper](../paper/SLAM_report.pdf) · [Overview and build commands](../README.md#reproduce-the-results)

A **recording** is an ordered set of images. A **trial** runs one system on one input once. A **pose** specifies the camera’s position and orientation. A **matched pose** comes from a frame whose timestamp can be associated with ground truth within 10 milliseconds. The three systems keep different subsets of the input images.

A **detection** is an interval that meets a rule. One trial can have many detections. For example, a trajectory can have both a rotation error and a position error. The same interval can also appear under two alignments. We count each rule at most once per trial in the paper’s frequency tables.

## From a figure to the measurements

| Paper | Question | Evidence |
|---|---|---|
| pp. 1–2 · Figures 1–2, Table 1 | What did we evaluate? | [274 trial summaries](../data/trials.csv) and [input frame identities](../data/frames.csv). The main comparison uses the 120 rows marked `held-out-natural`. |
| p. 3 · Table 2 | How many frames have a pose? | [Counts for five attempts](../results/natural.csv), [map errors](../data/accuracy.csv), [exact matches](../data/overlap.csv) and [interpolated matches](../data/grid.csv). |
| p. 4 · Figure 3, Table 3 | Did failures overlap? | [Detected intervals](../data/flags.csv), [run-level labels](../results/run_labels.csv), [pairwise intersections](../results/pairwise_timing.csv), [three-way intersections](../results/timing.csv) and [time until the recording ends](../results/loss_to_end.csv). |
| p. 5 · Table 4 | Which conditions coincide with failure? | [Window measurements](../data/windows.csv), [within-scene comparisons](../results/condition_by_scene.csv), [all contrasts](../results/condition_contrasts.csv) and [counts by recording](../results/joint_windows.csv) and [shared windows](../results/paired_windows.csv). |
| p. 6 · Figure 4, Table 5 | Does tracking return? | [Original and dimmed trials](../results/recovery_comparison.csv), [state and pose counts](../results/late_recovery.csv), [blur](../results/planar_blur.csv) and [learned methods](../results/learned_diagnostics.csv). |
| p. 7 · Figures 5–6, Table 6 | Why did the map fail to start? | [Frames 508–510](../results/keyframes.csv), [matched image pairs](../results/paired.csv), [attempt decisions](../results/decisions.csv) and [rejection counts](../results/gates.csv). |
| p. 8 · Table 7 | Can a successful start be physically wrong? | [Planar motion tests](../results/synthetic.csv). Two additional VGGT-SLAM attempts selected only one image each. Neither formed a submap, so the seven scored synthetic trials exclude them. |

## Two timing tests

**Sustained pose error (page 4).** For each recording and repeat, we compare the start and end times of F13 detections. Two intervals that only touch at an endpoint do not overlap. Filter the timing tables by `fit` before counting repeats.

**Any geometric warning (page 5).** This broader test asks whether any rule from F05 to F14 triggered during the same two seconds. Only four intervals on one recording had enough observations from all three systems. The table contains 20 rows because each interval was observed in five repeats. At 8–10 seconds on `ceiling_2`, MASt3R-SLAM showed sustained error and VGGT-SLAM showed scale drift. The two systems can trigger different rules within the same window.

## Reading the data

- Join the trial, accuracy, interval and window tables on `id`. Each time is in seconds from the first image. A blank measurement is unavailable. ORB-SLAM3 repeat indices identify attempts because this implementation exposes no random seed.
- Global alignment uses all matched positions in one connected map. Reference alignment uses the first ten seconds. The detector uses the position and orientation residuals after each alignment. A missing fit has a reason in the accuracy table.
- F01–F04 describe tracker behavior. F05–F14 describe geometry. VGGT-SLAM lacks a comparable tracker-state signal. A zero indicates that the rule did not fire. It can also arise from insufficient observations.
- The sustained-error rule F13 requires position error above 20 cm or orientation error above 10° with persistence. We test whether one interval per system has a positive-length intersection on the source clock. The `either` rows combine both fits. Shared image times and overlapping intervals are different measurements.
- F04 marks a loss without confirmed recovery at the end. Seven of the 18 ORB-SLAM3 runs with F04 in the main comparison had under half a second left. The tracker could not have demonstrated the required half-second of recovery in that time.
- In each condition comparison, the difference is the fraction of windows overlapping failure with the condition minus that fraction without it. We average only across recordings that contain both. Table 4 multiplies each difference by 100 for percentage points. A condition that begins after failure can still overlap it.
- The intervention table reports poses matched to ground truth. These counts describe where an estimate exists. They do not measure accuracy. In the initialization table, `matches`, `geometry` and `parallax` count rejections at each stage. The first 511 frames provide an equal-length comparison. The 740-frame row covers the entire darker run.

## What the code checks

The standard build verifies the input checksums, recomputes comparisons from trial records and windows, replays the ORB decision logic and regenerates the tables and figures. The [sensitivity table](../results/sensitivity_counts.csv) compares counts under the fixed rules and 32 alternatives. Blank cells indicate an unsupported tracker-state rule.

The optional pose replay uses a compressed numerical dataset. For each sequence the clock rows contain image time, nearest reference time, position and quaternion in x, y, z, w order. Trial rows contain states and final estimates grouped by map. Each map row contains the frame index, position and quaternion. The replay applies the 10 ms cutoff, fits each map, checks every defined position and orientation RMSE and compares the times and labels of all detections. Its source files are `src/replay.py`, `src/evaluator/metrics.py` and `src/evaluator/events.py`.

The analysis starts with measured trajectories, tracker states, window flags and diagnostic observations. It uses the recorded interpolation and sensitivity outputs. It does not rerun image feature extraction, neural inference or the SLAM back ends. The package includes the [rule definitions](EVALUATOR.md), [condition definitions](CHARACTERIZATION.md) and [evaluation protocol](PROTOCOL.md).
