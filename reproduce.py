"""Offline build and regression check. Run with a standard, non-optimized Python."""
import hashlib,os,sys
from pathlib import Path
if not __debug__:raise RuntimeError('Disable Python -O so verification is active')
os.chdir(Path(__file__).resolve().parent)
sys.path.insert(0,str(Path('src').resolve()))
Path('paper/figures').mkdir(parents=True,exist_ok=True)
for row in Path('data/inputs.sha256').read_text().splitlines():
 h,name=row.split('  ',1)
 if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=h:raise ValueError(name)
from verify import check
check()
import paper
assert paper.num==8
print('paper/SLAM_report.pdf rebuilt from included evidence.')
import figures
if '--poses' in sys.argv:
    from replay import check as replay_poses
    replay_poses()
