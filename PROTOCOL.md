# Evaluation protocol v1.0.0

We set the thresholds using three development recordings. The main comparison uses eight other recordings, each repeated five times per system. The reference settings specify the 14 detection rules. The 32 alternatives test how the results change when we vary thresholds and timing requirements. These labels still need independent validation.

## Comparing trajectories

Each system receives the same ordered images and retains its own selection of frames. Ground truth enters only after inference. The [trajectory evaluator](EVALUATOR.md) matches reference poses within 10 ms and aligns each connected map separately. We use a similarity transform because a monocular reconstruction has an unknown scale. The global fit uses the whole map. The reference fit uses the first ten seconds.

A fit needs four matched poses, at least 5 cm of ground-truth span and a ratio of at least 0.001 between the second and first singular values of the position cross-covariance. Where these requirements fail, the corresponding error is unavailable. The [accuracy table](accuracy.csv) records which fits succeeded.

## Comparing failures

Rules F01–F04 describe the tracker state. VGGT-SLAM has no equivalent state signal. Rules F05–F14 describe geometric errors. A missing estimate can leave us unable to test a rule. We compare recorded intervals on the input clock and count each label once per trial for the frequency tables. See the [evidence guide](EVIDENCE.md) for timing and recovery definitions.

The [input measurements](CHARACTERIZATION.md) are independent of the SLAM systems. For the condition analysis we use non-overlapping two-second windows from the first run. A geometric comparison requires at least three finite errors in a continuous segment from one map, with gaps of at most one second including the window edges. We compare the windows with and without a condition within each recording. The separate timing analysis uses all five repeats.

## Systems and repeats

- ORB-SLAM3 `4452a3c4ab75b1cde34e5505a36ec3f9edcdc4c4` used the original intrinsics, fixed feature settings and playback at the recorded rate. The binary exposes no seed control.
- MASt3R-SLAM `e6f4e3d474fad0e11f561482012be864ba8c3f17` used 384-pixel processing and a 512-keyframe buffer.
- VGGT-SLAM 2.0 `35327ac28b7d193df9ccc39ba6346052bb6f1207` estimated intrinsics from the images. It used BF16, a 50-pixel flow threshold and up to 16 new frames per submap with one shared frame.

The two learned systems used requested seeds 0–4 in Python, NumPy and PyTorch. Worker scheduling and GPU execution may vary. For ORB-SLAM3 the indices identify repeated attempts. Repeats measure variation on identical inputs and do not increase the number of independent scenes.

Implementation and configuration files are in `src/evaluator/` in the [complete study](slam-study.zip).
