# Limits of monocular SLAM
**A failure-cause benchmark**  
Rayane Sebti · VAMR · December 2026

[Read the eight-page report](SLAM_report.pdf) · [Download the complete reproduction package](slam-study.zip) · [Evidence map](EVIDENCE.md) · [Checksums](SHA256SUMS)

This study compares ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0 on ETH3D. The report compares failure patterns, input conditions and controlled perturbations. It ends with a case study of ORB-SLAM3. The archive includes 120 run-level label rows, the 274-trial inventory, condition contrasts and the evidence behind the tables.

## Reproduce the paper

**Run `python reproduce.py` from the repository root after installing the dependencies.** It verifies both checksums and extracts `slam-study.zip` into a new replay directory. It contains the complete working tree, including diagnostic traces, numerical measurements, original image examples, fonts and expected outputs. The other root scripts are source previews. The build runs their identical copies inside the extracted directory.

After cloning this repository, open a terminal in its root. Use Python 3.12. No GPU is needed.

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

The build checks input hashes, recomputes run-level failure patterns, condition contrasts and diagnostic comparisons and writes the tables under `results/` and the report to `SLAM_report.pdf` inside the new replay directory. It starts from recorded measurements. Independent reruns of the underlying SLAM systems and raw array checks require the original [private benchmark](https://github.com/rayanesebti/monocular-slam-failure-benchmark/tree/bc091a4) and additional resources. See the README inside the archive for details.

## Source and attribution

ETH3D SLAM training frames © ETH3D contributors. T. Schöps, T. Sattler and M. Pollefeys, BAD SLAM: Bundle Adjusted Direct RGB-D SLAM, CVPR 2019. [Original data](https://www.eth3d.net/slam_datasets) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Figure 4 digitally scales RGB values. Keep this research package private.
