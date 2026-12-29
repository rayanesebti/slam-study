# Limits of monocular SLAM: A failure-cause benchmark

**Rayane Sebti** · Vision Algorithms for Mobile Robotics · ETH Zürich · December 2026

[Read the paper (8 pages)](SLAM_report.pdf) · [Evidence by figure](EVIDENCE.md) · [Reproduce the results](#reproduce-the-results) · [Reproduction package](slam-study.zip) · [Checksums](SHA256SUMS)

<p align="center">
  <img width="32%" src="camera_shake_3_138.png" alt="Camera shake and blurred objects in ETH3D camera_shake_3"/>
  <img width="32%" src="ceiling_2_1350.png" alt="Bright light on the ceiling in ETH3D ceiling_2"/>
  <img width="32%" src="plant_scene_1_509.png" alt="Table and sofa in ETH3D plant_scene_1 at the key initialization decision"/>
</p>

*Original ETH3D inputs, left to right — camera_shake_3 · ceiling_2 · plant_scene_1.*

**How can an accurate trajectory hide a failed run?** A system can miss most frames and return a few accurate poses at the end. It can also keep reporting tracking while the trajectory drifts. We measure availability and error separately for **ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0**.

| Recordings | Validated executions | Primary comparison | Evidence |
|---|---|---|---|
| 11 from ETH3D | 247 benchmark + 27 diagnostic | 8 recordings × 3 systems × 5 attempts | 14 failure rules · 11 condition indicators |

## Shared failures and different recoveries

![Number of runs with unrecovered loss or sustained pose error, by recording and system](patterns.svg)

All three systems triggered sustained pose error in every repeat on `ceiling_2` and `einstein_flashlight`. On `camera_shake_3`, MASt3R-SLAM recovered in all five runs while ORB-SLAM3 ended without confirmed recovery. On `kidnap_1` the pattern reversed.

Only 21 of 40 repeated natural comparison blocks had any exact three-way frame match. The systems return poses at different times, so the data do not support an accuracy leaderboard.

[All 14 labels by recording](patterns.csv) · [120 individual trials](run_labels.csv) · [Condition contrasts](condition_contrasts.csv)

## Controlled changes and internal evidence

![One six-second attenuation window and the ORB-SLAM3 recovery timeline](recovery.svg)

In a separate **whole-recording** test on `plant_scene_1`, ORB-SLAM3 returned 66–76 GT-matched poses at ×0.90 and zero at ×0.80 across five attempts each. The two learned methods still returned poses. In one instrumented ORB-SLAM3 run at ×0.80, 347 of 363 matching attempts fell below 100 correspondences. The remaining 16 failed geometric checks. Page 7 traces the decision over three consecutive frames.

[Intervention counts](interventions.csv) · [Initialization decisions](gates.csv) · [Motion controls](synthetic.csv)

## Reproduce the results

Clone this repository or extract GitHub’s source ZIP. From the repository root, run the commands below. Python 3.12 is recommended. The launcher checks the PDF and archive hashes, then extracts the complete study to a new `replay-…/slam-study/` directory. The scripts and CSVs shown here are identical to those packaged for the build, except for the outer launcher. To edit the study, work in the extracted directory.

### Windows PowerShell

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reproduce.py
~~~

### Linux or macOS

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python reproduce.py
~~~

The verified build needs no GPU. It checks the included inputs, reconciles all 120 repeated runs, rebuilds the tables under `results/`, then generates `SLAM_report.pdf` and the two SVG figures. The prose is written for this frozen experiment. The scripts do not generate interpretations for different datasets.

### What can be reproduced?

| Stage | Inputs and access |
|---|---|
| Rebuild the analysis, tables and report | Included trial summaries, window counts, control data, native traces, images and fonts |
| Recompute pose alignment and event labels from raw estimates | The [original private project](https://github.com/rayanesebti/monocular-slam-failure-benchmark/tree/bc091a4) and its [evidence release](https://github.com/rayanesebti/monocular-slam-failure-benchmark/releases/tag/evidence-2026-12-08) require separate access |
| Repeat inference | Original RGB sequences, recorded software versions, model weights and compatible hardware |

The [source map](source_map.tsv) links 33 verified files to their original paths and Git blob IDs. The [evidence guide](EVIDENCE.md) identifies the inputs for each figure. The protocol is exploratory. The indicators await independent blinded validation, and repeated executions share the same images.

## Attribution

ETH3D frames © ETH3D contributors. T. Schöps, T. Sattler and M. Pollefeys, *BAD SLAM: Bundle Adjusted Direct RGB-D SLAM*, CVPR 2019. [Dataset](https://www.eth3d.net/slam_datasets) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The paper prints grayscale versions and recreates attenuation in Figure 4 under the same license. RGB source files are unchanged. Font licenses accompany the fonts. No blanket license is granted over upstream code or data. Keep this study private. No reviewer key, recordings, credentials or model weights are included.
