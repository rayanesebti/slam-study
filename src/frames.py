"""Re-extract unmodified supporting frames from the official ETH3D mono ZIPs."""
import hashlib,sys,zipfile,csv
from pathlib import Path
selection={'plant_scene_1':[0,190,380,455,508,509,510,544,590,739],'ceiling_2':[1282,1350,1414],'sofa_shake':[100,250,400],'camera_shake_3':[55,138,230]}
records=[]
for seq,indices in selection.items():
 with zipfile.ZipFile(Path(sys.argv[1])/(seq+'.zip')) as z:
  rows=z.read(seq+'/rgb.txt').decode().splitlines()
  for i in indices:
   stamp,name=rows[i].split()
   b=z.read(seq+'/'+name); target=f'paper/images/{seq}_{i}.png'
   Path(target).write_bytes(b)
   records.append([target,seq,i,stamp,name,hashlib.sha256(b).hexdigest()])
with open('data/frames.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow('file sequence idx timestamp original sha256'.split());w.writerows(records)
