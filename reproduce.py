"""Verify and unpack the study into a new directory; run its normal build."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

root = Path(__file__).resolve().parent
for row in (root / 'SHA256SUMS').read_text().splitlines():
    expected, filename = row.split('  ', 1)
    if hashlib.sha256((root / filename).read_bytes()).hexdigest() != expected:
        raise ValueError(f'Checksum mismatch: {filename}')
target = Path(tempfile.mkdtemp(prefix='replay-', dir=root))
with zipfile.ZipFile(root / 'slam-study.zip') as archive:
    archive.extractall(target)
study = target / 'slam-study'
subprocess.run([sys.executable, 'reproduce.py'], cwd=study, check=True)
print('Rebuilt report:', study / 'SLAM_report.pdf')
