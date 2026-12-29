"""Produce self-contained SVG figures for the repository from the same analysis as the paper."""
from analysis import *
from html import escape
ink='#20201f'; grey='#555450'; ochre='#a54220'
def start(w,h,desc):
 global svg
 svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img"><title>{escape(desc)}</title><rect width="100%" height="100%" fill="#faf9f6"/>']
def label(x,y,s,z=18,k=ink,weight=400,align='start',family='Arial, sans-serif'):
 svg.append(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{z}" fill="{k}" text-anchor="{align}" font-weight="{weight}">{escape(str(s))}</text>')
def rect(x,y,w,h,k):
 svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{k}"/>')
def finish(file):
 Path(file).write_text('\n'.join(svg+['</svg>'])+'\n',encoding='utf-8')
start(1200,610,'Failure labels on the eight repeated ETH3D recordings')
label(40,54,'When do the same failures recur?',34,ink,700,family='Georgia, serif')
label(40,90,'Each cell counts runs with evidence out of five attempts on the same recording.',21,grey)
label(540,144,'Loss without recovery',21,ink,700,'middle')
label(930,144,'Sustained pose error',21,ink,700,'middle')
rect(399,158,282,2,ink);rect(714,158,430,2,ink)
label(40,192,'Recording',18,grey,700)
for j,(k,m) in enumerate([('F04',0),('F04',1),('F13',0),('F13',1),('F13',2)]):
 x=[399,543,714,860,1006][j];label(x+69,192,models[m],16,grey,700,'middle')
 for i,r in enumerate(natural):
  y=207+i*42
  if j==0:label(40,y+26,r['sequence'],20)
  n=next(a[k] for a in patterns if a['model']==models[m] and a['sequence']==r['sequence'])
  palette=['#ebe9e4','#f7d5bc','#eab18c','#ce7952','#a94223','#762609'] if k=='F04' else ['#ebe9e4','#cfcfcb','#aaa9a3','#777773','#53534e','#22221f']
  rect(x,y,138,37,palette[n]);label(x+69,y+26,n,21,'#ffffff' if n>=3 else ink,700,'middle')
label(40,576,'Zero includes unsupported intervals. VGGT-SLAM provides no comparable tracker state for the recovery test.',18,grey)
finish('patterns.svg')
start(1200,410,'ORB-SLAM3 tracking state before, during and after software attenuation')
label(40,55,'What happened when brightness returned?',34,ink,700,family='Georgia, serif')
label(40,94,'plant_scene_1   /   ORB-SLAM3   /   All five repeats',20,grey)
def tx(t):return 42+1116*t/27.2421
rect(tx(14),165,tx(20)-tx(14),8,ochre)
label(tx(17),151,'RGB × 0.60   ·   14–20 s',19,ochre,700,'middle')
for a,b,s,k in [(0,9.5845,'Initializing','#d4d1c9'),(9.5845,14.7454,'Tracking',ink),(14.7454,27.2421,'No confirmed recovery',ochre)]:
 rect(tx(a),183,tx(b)-tx(a)-2,65,k)
 label((tx(a)+tx(b))/2,223,s,22,'#fff' if a else ink,700,'middle')
for time,lab in [(0,'0 s'),(9.5845,'9.58'),(14.7454,'14.75'),(20,'20'),(27.2421,'27.24 s')]:
 rect(tx(time)-1,250,1,10,ink);label(tx(time),283,lab,18,grey,400,'start' if time==0 else 'end' if time>27 else 'middle')
label(42,342,'Loss began 0.75 s after dimming. All 197 frames after restoration remained in initialization.',21,ink,700)
label(42,376,'Later recovery is unknown because the recording ends at 27.24 s.',19,grey)
finish('recovery.svg')
