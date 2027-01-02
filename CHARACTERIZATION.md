# ETH3D sequence characterization

The image analysis uses only the input images, camera calibration and measured camera motion. Each measurement keeps its source frame and time. Pair measurements describe the interval since the preceding image. The association step joins these measurements to failure intervals on the same clock. See the condition thresholds.

## Measurement definitions

| Quantity | Definition, units and uncertainty |
|---|---|
| Linear and angular velocity | Short-bracket interpolation uses linear translation and rotation SLERP. Accept brackets ≤35 ms or exact GT samples. For adjacent supported RGB endpoints ≤100 ms apart, report displacement / elapsed time in m/s and geodesic orientation difference / elapsed time in deg/s. These are interval averages. Retain GT validity, bracket width and pair endpoint support. No extrapolation or long-gap motion. |
| Near-pure rotation | Linear speed ≤0.05 m/s and angular speed ≥20°/s. This is a condition proxy that tolerates small translation. Other speed labels use ≥0.6 m/s and ≥90°/s. Individual flags and context-window prevalence are distinct. |
| Texture and spread | Resize to 640 px width with aspect ratio preserved. Shi–Tomasi corners use relative quality 0.01, 6 px minimum spacing and a cap of 500. Store count, corners per megapixel, cap indicator, the counts in a 4×6 grid and occupied-cell fraction. Low texture requires ≤500 corners/MP and occupancy ≤0.35. Corners in a capped image give a censored density. |
| Brightness and clipping | Use grayscale luma normalized to [0, 1]. Store mean and 10th, 50th and 90th percentiles. Low brightness uses mean ≤0.22. Dark or bright clipping proxies use fractions of luma ≤0.04 or ≥0.98, flagged at fractions ≥0.25 and ≥0.12 respectively. These thresholds are photometric proxies. They do not expose sensor clipping or exposure metadata. |
| Saturation | Report mean OpenCV HSV saturation / 255, a unitless color metric. Luma clipping is reported separately. |
| Lighting-change proxy | Report signed and absolute mean luma change per second, plus total variation between normalized 32-bin luma histograms per second, (half the sum of absolute bin differences divided by elapsed time). Flag when both absolute mean change ≥0.5/s and histogram change ≥0.8/s. Motion, field-of-view changes and auto-exposure can produce the same signature. |
| Blur proxies | Compute variance of the discrete Laplacian of normalized luma and the mean gradient structure tensor. Report its trace and (lambda_min/lambda_max), with the ratio unavailable on a near-flat image. The provisional directional-blur flag requires Laplacian variance ≤0.0003, eigenvalue ratio ≤0.55 and ≥500 corners/MP. Directional scene texture can pass this rule and uniform blur can fail it. |
| Correspondence quality and overlap proxy | Track prior-frame corners with pyramidal Lucas–Kanade (21 px patch, three levels beyond level zero). Keep successful in-image forward tracks that return within 1 px on backward tracking. Report attempted, forward, checked and accepted counts where available, forward–backward error median and P90, median accepted LK patch error in gray levels, accepted displacement in px, track grid occupancy and accepted/attempted ratio. Interpret survival as overlap evidence only with ≥15 attempted features. Flag ratio ≤0.45. Blur, occlusion, fast motion, bad lighting and repetitive patterns can also reduce survival. |
| Rotation-compensated parallax | With at least 15 accepted tracks and both reference rotations, rotate the first camera ray into the second camera frame. Measure its angle to the observed ray using intrinsics scaled for the resized image. Record the median, 90th percentile and track count. A median at or below 0.12° indicates little residual parallax. Moving objects, incorrect matches or calibration errors may also influence this value. |

Sample counts, time gaps and spatial coverage describe how much evidence supports each measurement. These indicators can suggest explanations for errors. They cannot isolate a cause on their own.

Implementation and configuration files are in `src/evaluator/` in the [complete study](slam-study.zip).
