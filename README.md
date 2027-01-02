# Limits of monocular SLAM: A failure-cause benchmark

**Rayane Sebti** · Vision Algorithms for Mobile Robotics · ETH Zürich

[Read the eight-page paper](SLAM_report.pdf) · [Explore the evidence](EVIDENCE.md) · [Reproduce the results](#reproduce-the-results)

<p align="center">
  <img width="32%" src="camera_shake_3_138.png" alt="Blurred tabletop during rapid camera motion"/>
  <img width="32%" src="ceiling_2_1350.png" alt="Bright strip light against a dark ceiling"/>
  <img width="32%" src="plant_scene_1_509.png" alt="Sofa and table at frame 509 of the initialization test"/>
</p>

*ETH3D input frames from camera_shake_3, ceiling_2 and plant_scene_1, from left to right.*

**How can a system achieve a position error of 1.06 cm and still miss most of a recording?** On `camera_shake_1`, ORB-SLAM3 returned only 11 camera poses. All came from the last 0.56 seconds. The error score describes that short interval.

We compare **ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0**. Each estimates a camera’s position and orientation from a sequence of images. We ask when it returns an estimate, whether its tracker reports success and how closely the estimate matches the measured camera motion.

## Which failures recur?

We used three ETH3D recordings to develop the evaluation. We then fixed the rules and ran each system five times on eight further recordings. The chart summarizes these **120 runs**. A cell counts how many runs triggered a rule at least once. The two columns on the left use tracking states. The three on the right use pose errors.

![Repeated loss without confirmed recovery and sustained pose error on eight recordings](patterns.svg)

On `sofa_shake`, ORB-SLAM3 never initialized in five attempts. It therefore had no trajectory to score. A zero in the pose-error columns can mean that the system supplied too little information. On `ceiling_2`, MASt3R-SLAM reported tracking on 1,525 of 1,535 frames in its first run, yet the trajectory contained sustained error.

## Did the systems fail at the same time?

![First 15 seconds of the flashlight sequence, with separate bars for each system](timing.svg)

All three systems triggered the sustained-error rule in every run on `ceiling_2` and `einstein_flashlight`. Across these ten comparisons, **none had a time interval flagged for all three systems at once**. This leaves open the possibility of undetected overlap. The systems selected different frames, and only 21 of 40 recording–repeat combinations provided even one exact three-way pose match. The maximum was three. We therefore report each system’s errors with its own observation counts.

[Counts by recording](patterns.csv) · [Individual runs](run_labels.csv) · [Timing comparisons](timing.csv) · [Condition associations](condition_contrasts.csv)

## What changed when the images were darker?

![ORB-SLAM3 initialization and loss of tracking when the image intensity was reduced for six seconds](recovery.svg)

**After initialization.** On the unchanged `plant_scene_1` recording, ORB-SLAM3 briefly lost tracking near 15 seconds in four of five runs. All four recovered by 17.26 seconds. When we reduced pixel values to 60% between 14 and 20 seconds, all five runs lost tracking at 14.75 seconds. None recovered before the recording ended at 27.24 seconds.

**During initialization.** In a separate experiment we dimmed the entire recording. At 90% intensity, ORB-SLAM3 returned 66–76 poses across five runs. At 80%, it returned none. Both learned systems still supplied poses. The outcome depended on the scene. ORB-SLAM3 returned 101 matched poses in a single test at 40% intensity on `planar_2`.

**Inside ORB-SLAM3.** In an instrumented run at 80%, 715 of 740 images contained more than 100 detected features. Matching those features across images was harder. Of 363 attempts, 347 fell short of 100 matches. Geometric checks rejected the remaining 16. Page 7 follows the decision across three frames.

[Ten recovery runs](recovery_comparison.csv) · [Input changes](interventions.csv) · [Initialization checks](gates.csv) · [Synthetic controls](synthetic.csv)

## Reproduce the results

Use Python 3.12 from the directory containing this README. The commands rebuild the paper, figures and tables on a CPU. The optional `--poses` argument also recomputes map alignments, errors and timed failure labels from the included measurements. No GPU, model downloads or full video sequences are needed for either command.

**Windows PowerShell**

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reproduce.py
~~~

**Linux or macOS**

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python reproduce.py
~~~

The launcher verifies the [reproduction package](slam-study.zip) and paper against [SHA256SUMS](SHA256SUMS), then creates a new `replay-…/slam-study/` folder. It prints the path to the rebuilt PDF. The tables are in that folder’s `results/` directory. To modify the analysis, edit the files inside that folder and run its build script. To include the trajectory replay, append `--poses` to the last command. The replay checks 274 trials, 930 defined position or orientation errors and 1,767 timed detections. Several detections can describe the same failure.

### Scope and attribution

The 247 benchmark trials include the 120 main runs, nine development runs, 111 tests on modified recordings and seven synthetic trials. Another 27 runs logged internal decisions. The [evidence guide](EVIDENCE.md) explains the two additional synthetic attempts without a trajectory and how to interpret missing scores.

The 14 failure rules are exploratory. The 11 image and motion indicators identify possible contributing conditions. Independent assessment of the labels remains open. Repeating inference would require the complete input sequences, model implementations and weights.

Images and derived ETH3D measurements © ETH3D contributors, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). T. Schöps, T. Sattler and M. Pollefeys, *BAD SLAM*, CVPR 2019. [ETH3D dataset](https://www.eth3d.net/slam_datasets). The middle panel in Figure 4 reproduces digital attenuation. Adaptations retain the same license.
