# Trajectory metrics and failure rules

This reference describes protocol 2 in the evaluator, metric implementation, failure rules and provisional configuration. All thresholds below are development values. The mathematical trajectory quantities are conventional, while the support policy, event rules and empirical thresholds are benchmark choices.

## Time, support and alignment

Each pose stream is final, camera-to-world, quaternion xyzw. Time (t) is measured from the first source image. A pose joins to the nearest source frame within 10 µs. A source frame joins to nearest GT within 10 ms, with earlier ties. The per-frame table preserves signed GT offset, validity, state and export status. A pose file rejects nonfinite values, unordered or repeated timestamps, and quaternion norm errors above 0.001. It renormalizes accepted quaternions.

Fit each map independently with the similarity minimizing `sum ||s Q p̂ᵢ + b − pᵢ||²`, where `Q ∈ SO(3)`, `s > 0`. Global fitting uses all matched samples. Reference fitting uses only samples in the first 10 seconds. Both require ≥4 samples, GT bounding-box diagonal ≥0.05 m and second-to-first cross-covariance singular-value ratio ≥0.001. Record scale, rotation, translation, fit RMSE, condition ratio, fit count and fitted time span. Weak excitation can still affect orientation after a position-only fit. There is no fallback reference segment, piecewise realignment for APE/RPE, or transform between independent maps.

A continuous pose-support segment stops across pose gaps >1 s, frames with invalid GT, or frames whose logged state differs from tracking. For VGGT-SLAM, which lacks this state, the evaluator uses graph support without claiming continuous tracking. Local pairs and windows stay in one segment. Per-pose APE can still be measured at an associated exported pose outside continuous tracking. Windows have widths 2, 5 and 10 s and step 0.5 s. A window requires ≥5 matched poses in one segment with a first-to-last span ≥60% of the nominal width. Windows report actual support bounds. A valid event onset is typically only localized to its evidence interval or sample cadence.

## Continuous metrics

Let `(p,R)` be GT, `(p̃,R̃) = (s Q p̂ + b, Q R̂)` the aligned estimate, and `angle(U)` the geodesic angle of rotation `U`. Positions and errors are in meters after alignment. Reported angles are in degrees. Nulls indicate unavailable values.

| Metric | Definition and limitation |
|---|---|
| Export density and coverage | Unique input IDs with a final export divided by input count. Also report input count, GT-evaluable input count, export count and GT-evaluable exports. Compute per-map export count and first–last span. Adaptive keyframe schedules prevent estimating expected-output coverage. |
| Tracker state and timing | Count frames by reported state and divide tracking frames by inputs. First tracking time, first export time and largest adjacent gap in ordered export times are reported separately. Export gaps can span independent maps and represent sampling or tracking, so the gap is a descriptive availability statistic. F03/F04 supply classified loss count, longest classified duration and unrecovered onset. |
| Position APE | `||p̃ᵢ − pᵢ||`. Compute matching count, RMSE, median, P95 and maximum. Global fitting can redistribute error. |
| Orientation APE | `angle(Rᵢᵀ R̃ᵢ)`. Same summaries; depends on the position-derived alignment rotation. |
| Relative pose errors | For endpoints `i,j`, form `E = (Tᵢ⁻¹ Tⱼ)⁻¹ (T̃ᵢ⁻¹ T̃ⱼ)`. Report translation norm and rotation angle. Rotation RPE is available without Sim(3); translation is unavailable without scale. Also retain the equivalent signed translation residual in GT world coordinates and the rotation log vector in GT world coordinates. |
| Pair selection and normalization | Consecutive supported poses plus nearest forward endpoint for horizons 0.5/1/5/10 s (±0.2 s) and 0.5/1/1.5/2 m (±0.1 m). GT cumulative travel sums nearest-associated GT displacements over source frames. Report achieved elapsed time, distance, pair count, endpoint displacements and rotation magnitudes. Normalized translation RPE divides by GT travel ≥0.03 m. Local pairs crossing missing GT or tracker-state gaps are excluded. |
| RPE summaries and exceedances | Count, RMSE, median, P95 and maximum of finite translation RPE, orientation RPE, normalized translation RPE, achieved time and achieved GT travel per horizon. Count normalized ratios >0.20 and 1 s rotation samples >5°. These two counts are descriptive, with the translation ratio also used by F12. |
| Accuracy among exports | For position tolerances 0.05/0.10/0.20/0.50 m, count valid exports with position APE at or below tolerance. Also count joint success with orientation APE ≤5/10/20°. Divide by finite aligned, GT-matched exports. Expected accuracy-aware coverage is null. Exact common-support comparisons intersect frame IDs after excluding multi-map ambiguity and use original per-map global fits. |
| Error growth and exposure | Per support window, median APE and least-squares APE slope against actual sample time. For position APE >0.20 m, record first crossing and sample count. The duration sums only supported consecutive intervals with both endpoints above threshold, and its fraction divides by all such supported interval time, including intervals below threshold. This is a conservative sampled duration, with no crossing interpolation. |
| Local path and scale | Report GT source-path length, GT path sampled at the matched pose IDs, aligned estimated path, GT and estimated angular path sums. Path ratio is aligned estimated path / matched GT path when the latter ≥0.03 m. Fit a separate raw-to-GT local similarity with the same quality guards. Record local scale, conditioning, fit RMSE and the fixed-scale/local-scale ratio. These local fits are diagnostics; they do not alter APE/RPE. Path ratios are sensitive to jitter, sampling and wrong motion direction. |
| Scale change and spread | For local fit RMSE ≤0.05 m, record `log(s_local)`. Between neighboring supported windows in the same segment, record its signed change and absolute change / elapsed window-start time. Summarize standard deviation of the accepted log scales and max `abs(s_fixed/s_local − 1)` over finite local ratios. Overlapping windows and multiple widths share samples. |
| Freezing, stationary motion and jitter signals | Freeze score `1 − L_est/L_GT` for matched translation path and for rotation path when GT exceeds the motion floor. Retain estimated path/angle for stationary GT windows. Consecutive RPE magnitudes divided by elapsed time give residual rates. For jitter, divide the signed residual vectors by interval duration, then take neighboring differences `a,b` over three contiguous pairs. Proxy equals `min(||a||,||b||)` when `a·b < 0` and zero otherwise. This measures alternating residual rates, with cadence sensitivity and no frequency-domain interpretation. |

## Exact provisional failure rules

Operational events use tracker states on the source clock. After the first tracking sample, failure states are initializing, not started, recently lost, lost or relocalizing. A tracking stretch must span ≥0.5 s between its first and last samples to confirm recovery. Shorter tracking stretches inside a loss episode are bridged. Unknown state interrupts observation. State-based recovery can precede geometric recovery.

Continuous geometric rules marked **episode** enter when the signal is strictly above its threshold (h). After entry, values above (0.7h) sustain it. At least two active samples with first-to-last support-start times spanning ≥0.5 s are required. A supported low stretch spanning ≥0.5 s confirms recovery at the first low sample. Missing measurements, support segmentation, loss of chronological order and a gap >1 s beyond prior support end censor the observation. The shortest configured window supplies the rules labeled **2 s**. F10 and F12 use direct evidence intervals and have no rule-specific recovery estimate.

| ID | Exact trigger under the default profile |
|---|---|
| F01 initialization failure | No tracking sample and all observed states are initializing or not started. Censor at sequence end. No inference about crashes or ambiguous empty exports. |
| F02 delayed initialization | First tracking sample ≥2 s after source start. Interval ends at that sample. |
| F03 temporary localization loss | Post-init failure state until confirmed tracking recovery, with duration ≥0.5 s. |
| F04 unrecovered localization loss | Post-init failure state with no confirmed recovery at run end. No minimum duration. Unknown state instead yields ambiguous F03/F04. |
| F05 freezing | **2 s episode** in either path channel. Estimated path / GT path <0.05. Require matched GT translation ≥0.03 m or GT angular path ≥5° respectively. |
| F06 scale drift proxy | **2 s episode** with absolute adjacent-window log-scale slope >log(1.20)/2 s, using local fit RMSE ≤0.05 m. Direction can vary; label is ambiguous and can coincide with F07. |
| F07 scale jump proxy | Two adjacent **2 s** local-fit windows in the same segment with RMSE ≤0.05 m and `abs(Δ log scale) > log(1.20)`. Event bounds are the union of their support. |
| F08 rotational drift | **Episode** where the orientation APE slope exceeds 2°/s, evaluated separately for 2, 5 and 10 s. |
| F09 translational drift proxy | **Episode** where position APE slope exceeds 0.04 m/s over 2, 5 or 10 s. Translation, scale and rotation contributions cannot be uniquely attributed. |
| F10 bracketed pose divergence | Single consecutive pair with translation RPE >0.15 m or rotation RPE >12°. Bound by pair endpoints. |
| F11 jitter proxy | **Episode** where alternating residual-rate proxy exceeds 0.35 m/s or 25°/s. Require three contiguous supported pairs per measurement. |
| F12 global inconsistency proxy | Supported 10 s pair with endpoint position APE >0.20 m and normalized translation RPE >0.20, containing ≥5 finite normalized 1 s pairs with median ≤0.20. The code uses the longest configured time horizon and a distinct local horizon closest to 1 s. This tests temporal inconsistency; no independent revisit detector is implemented. |
| F13 sustained inaccurate estimation | **Episode** of position APE >0.20 m or orientation APE >10° on consecutive supported observations in one segment. |
| F14 spurious stationary motion | **2 s episode** of estimated path >0.05 m with matched GT path ≤0.01 m, or estimated angular path >8° with GT angular path ≤2°. |

Within a map and view, overlapping detections for one label merge into an evidence record containing peak/support/threshold evidence. The report has separate evidence and temporal-interval counts. The temporal count unions all genuinely overlapping evidence intervals within the run, across labels and views. Touching intervals remain distinct. A union can combine multiple physical events and disjoint detections can describe one physical event. The physical event count stays null. Recovery stays attached to each evidence record. Association uses the temporal groups for summary and retains individual evidence context for inspection.


Implementation and configuration files are in `src/evaluator/` in the [complete study](slam-study.zip).
