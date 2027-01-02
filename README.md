# Limits of monocular SLAM: A failure-cause benchmark

**Rayane Sebti** · Vision Algorithms for Mobile Robotics · ETH Zürich

**When three monocular SLAM systems see the same images, do they make the same errors at the same time?**

[Read the paper](SLAM_report.pdf) · [Find the data behind each figure](EVIDENCE.md) · [Run the analysis](#reproduce-the-results)

<p align="center">
  <img width="32%" src="camera_shake_3_138.png" alt="Tabletop blurred by camera motion"/>
  <img width="32%" src="ceiling_2_1350.png" alt="Bright strip light against a dark ceiling"/>
  <img width="32%" src="plant_scene_1_509.png" alt="Sofa and table at frame 509 of the initialization test"/>
</p>

*ETH3D frames from camera_shake_3, ceiling_2 and plant_scene_1, from left to right.*

On `camera_shake_1`, ORB-SLAM3 achieved a position error of **1.06 cm**. All 11 estimates came from the last **0.56 seconds** of an 11.69-second recording. The score tells us nothing about the first eleven seconds.

We compared ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0 on 11 ETH3D recordings. Each estimates the position and orientation of a moving camera from images. We kept the time of each estimate so we could compare errors and see how long the camera went untracked.

## The same scenes, different timing

We used three recordings to develop the evaluation. We then fixed the rules and ran each system five times on eight other recordings, giving **120 runs** in the main comparison.

![Runs with a tracking loss still unresolved at the end or a sustained pose error](patterns.svg)

Two recordings stand out. On `ceiling_2` and `einstein_flashlight`, all three systems showed sustained pose error in every repeat. We flagged errors above 20 cm in position or 10° in orientation that persisted for at least half a second. The [full rule](EVALUATOR.md) specifies when an error ends.

![Sustained error intervals in the first 15 seconds of the flashlight recording](timing.svg)

**MASt3R-SLAM and VGGT-SLAM had overlapping error intervals in all ten comparisons. We found no interval of sustained error shared by all three systems.** In the first flashlight run, MASt3R-SLAM’s first interval ended at 2.73 seconds. ORB-SLAM3’s began at 12.42 seconds.

Pale stretches in the figure can also mean missing estimates. The systems choose different images to keep. At most three frames in any repeat had a matched pose from all three systems. These data cannot tell us which system was most accurate over the entire recording.

[Per-run labels](run_labels.csv) · [Pairwise overlap](pairwise_timing.csv) · [Three-way overlap](timing.csv) · [Two-second windows](paired_windows.csv)

## What dimming changed

On `plant_scene_1`, ORB-SLAM3 often lost tracking near 15 seconds. We replayed the same images after reducing their pixel values to 60% from 14 to 20 seconds.

| Input | Lost tracking during the interval | Recovered by the end |
|---|---:|---:|
| Original | 4 of 5 runs | 4 of 4 losses |
| Dimmed for six seconds | 5 of 5 runs | 0 of 5 losses |

![Tracking before, during and after the six-second change in intensity](recovery.svg)

The original recording was already difficult. **The clearest change was that ORB-SLAM3 stopped recovering.** It had another 7.24 seconds at normal brightness in each run.

A separate test asked why the system sometimes failed to start. When we dimmed the entire recording to 80%, ORB-SLAM3 never initialized in five attempts. Both learned systems still returned poses. In one instrumented ORB-SLAM3 run, 715 of 740 images had over 100 detected features. The bottleneck was matching them across images. Only 16 of 363 attempts reached the geometric checks, and those checks rejected all 16. Page 7 of the paper follows the decision across three consecutive frames.

[Recovery times](recovery_comparison.csv) · [Input changes](interventions.csv) · [Matching and reconstruction](gates.csv)

## Conclusion

A shared failure label identified difficult recordings, but it could not tell us when the systems went wrong. The dimming experiment showed why timing matters. A count of tracking losses would put the original and dimmed runs almost level, even though only the original runs recovered. Reporting **which frames have a pose and how long recovery takes** distinguishes a short interruption from losing localization for the rest of the run.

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

The build verifies the [complete study](slam-study.zip) and extracts it into a fresh `replay-…/slam-study/` directory. Inside it, `paper/` contains the PDF and figures, `docs/` explains the methods, `src/` holds the analysis, `data/` contains the measurements and `results/` holds the tables. To edit the analysis, work in that directory and run its `reproduce.py`. To include the trajectory replay, append `--poses` to the last command. The replay checks 274 trials, 930 defined position or orientation errors and 1,767 timed detections. Several detections can describe the same failure.

[Analysis code](analysis.py) · [Trial summaries](trials.csv) · [Results](patterns.csv) · [Evaluation protocol](PROTOCOL.md)

### Scope and attribution

The 247 benchmark trials include the 120 main runs, nine development runs, 111 tests on modified recordings and seven synthetic trials. Another 27 runs logged internal decisions. The [evidence guide](EVIDENCE.md) explains the two additional synthetic attempts without a trajectory and how to interpret missing scores.

The 14 failure rules are exploratory. The 11 image and motion indicators identify possible contributing conditions. Independent assessment of the labels remains open. Repeating inference would require the complete input sequences, model implementations and weights.

Images and derived ETH3D measurements © ETH3D contributors, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). T. Schöps, T. Sattler and M. Pollefeys, *BAD SLAM*, CVPR 2019. [ETH3D dataset](https://www.eth3d.net/slam_datasets). The middle panel in Figure 4 reproduces digital attenuation. Adaptations retain the same license.
