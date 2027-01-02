"""Build the report and tables in a fresh folder from the included numerical evidence."""
from pathlib import Path
import hashlib, sys, subprocess, tempfile, zipfile
root=Path(__file__).resolve().parent
for row in (root/'SHA256SUMS').read_text().splitlines():
    expected, name=row.split('  ',1)
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:
        raise ValueError(f'Checksum mismatch for {name}')
target=Path(tempfile.mkdtemp(prefix='replay-',dir=root))
with zipfile.ZipFile(root/'slam-study.zip') as package:
    package.extractall(target)
study=target/'slam-study'
subprocess.run([sys.executable,'reproduce.py',*sys.argv[1:]],cwd=study,check=True)
print('Rebuilt report', study/'paper/SLAM_report.pdf')
