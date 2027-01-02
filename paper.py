"""Print-ready two-column research paper. Run through reproduce.py."""
from analysis import *
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from html import escape
from reportlab.lib.colors import HexColor
rust='#a54220'; charcoal='#22221f'
def shade(g,stroke=False):
 if isinstance(g,str):(c.setStrokeColor if stroke else c.setFillColor)(HexColor(g))
 else:(c.setStrokeGray if stroke else c.setFillGray)(g)
W,H=A4
L=47;B=W-L;U=B-L;gap=18;C=(U-gap)/2;D2=B-C
for name,style in zip('RBIX',['Regular','Bold','Italic','BoldItalic']):
 pm.registerFont(TTFont(name,'paper/fonts/serif/LiberationSerif-'+style+'.ttf'))
for name,style in zip('ST',['400Regular','700Bold']):
 pm.registerFont(TTFont(name,'paper/fonts/inter/Inter_'+style+'.ttf'))
pm.registerFontFamily('R',normal='R',bold='B',italic='I',boldItalic='X')
c=Canvas('paper/SLAM_report.pdf',pagesize=A4,invariant=1)
c.setTitle('Limits of monocular SLAM: A failure-cause benchmark')
c.setAuthor('Rayane Sebti')
c.setCreator('VAMR research report')
c.setSubject('Comparative failure analysis of ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0 on ETH3D')
def text(x,t,s,z=10,f='R',a=0,g=0):
 s=str(s);w=pm.stringWidth(s,f,z);x-=a*w
 assert x>=0 and x+w<=W,(s,x,w)
 shade(g);c.setFont(f,z);c.drawString(x,H-t,s)
def rule(x,t,u,v=None,g=0,l=.55):
 shade(g,True);c.setLineWidth(l);c.line(x,H-t,u,H-(t if v==None else v))
def box(x,t,w,h,g=0):
 shade(g);c.rect(x,H-t-h,w,h,fill=1,stroke=0)
def point(x,t,r=2,g=0,edge=0):
 shade(g);c.setStrokeGray(0);c.setLineWidth(.8);c.circle(x,H-t,r,fill=1,stroke=edge)
def para(x,t,w,s,z=10.65,lead=13.55,after=6,align=4,indent=0):
 p=Paragraph(s,ParagraphStyle('body',fontName='R',fontSize=z,leading=lead,alignment=align,spaceShrinkage=0,firstLineIndent=indent,splitLongWords=False))
 _,h=p.wrap(w,950)
 for frag in p.blPara.lines:
  free=frag[0] if type(frag)==tuple else frag.extraSpace
  if free < -1:print('Text overflow',num,s[:55],free)
 p.drawOn(c,x,H-t-h);return t+h+after
def begin(n,title):
 global num,y
 num=n;c.bookmarkPage('s'+str(n));c.addOutlineEntry(title,'s'+str(n))
 if n>1:
  text(L,30,'Limits of monocular SLAM',9,'I')
  text(B,30,'R. Sebti    /    VAMR 2026',8.5,'R',1)
  rule(L,37,B,g=.22);text(L,64,title,18,'B');y=76
def end():
 print('PAGE',num,'content end',round(y))
 assert y<795
 text(W/2,816,str(num),10,'R',.5)
 c.showPage()
def cols(one,two,lead=14.35,z=11.05,pad=6,space=8):
 global y
 ends=[]
 for x,group in zip([L,D2],[one,two]):
  t=y
  for a in group:
   if callable(a):t=a(x,t,C)
   elif a[0]=='#':
    if t!=y:t+=3
    text(x,t+11,a[1:],12.5,'B');t+=17
   else:t=para(x,t,C,a,z,lead,pad)
  ends.append(t)
 print('columns',*[round(h) for h in ends])
 y=max(ends)+space
def caption(tag,s,after=9):
 global y
 y=para(L,y,U,'<b>'+tag+'.</b> '+s,9.4,11.55,after)
def table(head,rows,ww,h=16,z=9.6,left=(0,),strong=(),breaks=()):
 global y
 rule(L,y,B,l=.9)
 for j,row in enumerate([head]+rows):
  x=L
  if j in breaks:rule(L,y,B,l=.38)
  for i,(s,d) in enumerate(zip(row,ww)):
   w=U*d/sum(ww);f='B' if j==0 or j in strong else 'R'
   if pm.stringWidth(str(s),f,z)>w-6:print('Wide cell',num,s,w)
   text(x+3 if i in left else x+w-3,y+(h+z*.68)/2,s,z,f,0 if i in left else 1)
   x+=w
  y+=h
  if j==0:rule(L,y,B)
 rule(L,y,B,l=.85);y+=11
def photos(items):
 global y
 w=(U-5*(len(items)-1))/len(items);h=w*458/739
 for i,(s,j,label,m) in enumerate(items):
  im=Image.open(f'paper/images/{s}_{j}.png').convert('RGB')
  if m!=1:im=Image.fromarray(np.rint(np.array(im)*m).astype('uint8'))
  x=L+i*(w+5);c.drawImage(ImageReader(im),x,H-y-h,w,h)
  text(x+w/2,y+h+12,label,9.3,'I',.5)
 y+=h+20
def rng(v):return str(v[0]) if v[0]==v[-1] else f'{v[0]}–{v[-1]}'
def heading(s):
 global y
 text(L,y+12,s,13,'B');y+=20
begin(1,'Limits of monocular SLAM: A failure-cause benchmark')
text(W/2,63,'Limits of monocular SLAM:',26,'B',.5)
text(W/2,92,'A failure-cause benchmark',26,'B',.5)
text(W/2,120,'Rayane Sebti',13,'B',.5)
text(W/2,137,'ETH Zürich     ·     Vision Algorithms for Mobile Robotics     ·     January 2027',10,'R',.5)
rule(L,151,B,l=.75)
y=163
y=para(L+15,y,U-30,'<b>Abstract.</b> When monocular SLAM systems process the same images, do they make the same errors at the same time? We compared ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0 on 11 ETH3D recordings. In five repeats on each of eight test recordings, two scenes consistently produced sustained pose errors in all three systems. The two learned systems had overlapping error intervals in all ten comparisons on these scenes. No interval was common to all three. Sparse estimates limit how precisely we can compare timing. A controlled test separated the onset of tracking loss from recovery. On the original recording, ORB-SLAM3 lost tracking in four of five runs and recovered each time. When we dimmed the same six seconds, it lost tracking in all five runs and never recovered before the recording ended. A trajectory error alone misses this difference.',10.65,13.45,11)
rule(L,y,B,l=.55);y+=14
photos([('camera_shake_3',138,'(a)  camera_shake_3',1),('ceiling_2',1350,'(b)  ceiling_2',1),(plant,509,'(c)  plant_scene_1',1)])
caption('Figure 1','RGB frames from the ETH3D benchmark [1]. We use these recordings to examine (a) how long a tracker has to recover, (b) whether a tracker can report success while its poses are inaccurate and (c) how dimming affects initialization and recovery.')
cols(['#1   Introduction',
'Monocular simultaneous localization and mapping (SLAM) estimates the position and orientation of a moving camera from its images while building a map. Together, position and orientation define a pose.',
'Consider the recording <i>camera_shake_1</i>. ORB-SLAM3 achieved a root mean square position error of 1.06 cm. All 11 poses used to compute that number came from the final 0.56 s of an 11.69 s recording. The score says little about the first eleven seconds.',
'A tracker can also report success while its position estimate drifts. To tell whether two systems struggle with the same part of a recording, we need to know when they lost track, when their estimates were wrong and which frames we could actually score.'],
['#1.1   Comparing failures on the same images',
'We compare one system that matches hand-designed features with two that learn visual representations. Each selects its own keyframes, the images it uses to build the map. We match each estimated pose to the measured camera trajectory, or ground truth (GT), using the original image time.',
'The study comprises 247 benchmark trials and 27 runs with additional internal measurements. Repeats show how results vary on identical images. All eleven recordings come from ETH3D [1].',
'Our main comparison uses five runs per system on eight recordings. We first compare the timing of errors. We then test whether dimming the same images changes how the systems respond. In a final case study, we trace one failed start through the matching and reconstruction steps of ORB-SLAM3.'],space=0)
end()

begin(2,'2   Experimental design')
cols(['#2.1   Systems and inputs',
'<b>ORB-SLAM3</b> [2] matches distinctive image points across calibrated views and triangulates their 3D positions. We kept its feature settings fixed and played images at their recorded rate. The tracker logs when it starts, loses track and recovers.',
'<b>MASt3R-SLAM</b> [3] learns to match points across images. We supplied calibration and used 384-pixel processing with a 512-keyframe buffer for the repeated comparison. Its logs distinguish tracking from attempts to recover the camera pose.',
'<b>VGGT-SLAM 2.0</b> [4] estimates camera calibration from images. It selects views using a 50-pixel flow threshold and builds local maps of up to 16 new views plus one shared view. It provides no comparable tracking state.'],
['#2.2   Experimental units',
'One trial runs one system once on a given input. We developed the evaluation on <i>desk_3</i>, <i>camera_shake_1</i> and <i>ceiling_1</i>. We fixed the rules before testing eight more recordings. A complete log can document a run that returned no poses.',
'Each system ran five times on each of the eight recordings. For the learned methods we seeded Python, NumPy and PyTorch with values 0–4. Parallel execution can still vary. ORB-SLAM3 had no seed control, so its five runs are repeated attempts.',
'We screened changes to the images and repeated selected conditions. We count runs with extra diagnostic logging separately because instrumentation can change the execution.'])
caption('Table 1','Trial counts by purpose. The main comparison comprises 8 recordings × 3 systems × 5 runs. Two additional synthetic VGGT-SLAM trials selected only one image each. Neither built a local map, so both appear separately in Table 7.',5)
table(['Cohort','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM','Total'],[['Development',3,3,3,9],['Repeated natural recordings',40,40,40,120],['Perturbations and repeat tests',37,37,37,111],['Synthetic controls',3,3,1,7],['Benchmark subtotal',83,83,81,247],['Instrumented diagnostics',9,9,9,27],['All validated trials',92,92,90,274]],[171,91,103,91,45],16.7,9.8,strong=(5,7),breaks=(5,7))
heading('2.3   Independent measurements on a common clock')
for i,(a,b,d) in enumerate([('Images, calibration, GT','Measure input conditions','Condition intervals'),('Images, model settings','Estimate and score poses','Failure intervals')]):
 for j,s in enumerate([a,b,d]):
  x=L+j*177;w=147
  box(x,y,w,25,['#faeee6','#efece6'][i])
  for off in [0,25]:rule(x,y+off,x+w,g=rust if not i else charcoal)
  for side in [x,x+w]:rule(side,y,side,y+25,g=rust if not i else charcoal)
  text(x+w/2,y+16,s,9.7,'B',.5)
  if j<2:
   rule(x+w+4,y+12.5,x+172)
   for o in [-3,3]:rule(x+167,y+12.5+o,x+172,y+12.5)
 y+=31
caption('Figure 2','We use frame numbers and time from the first image to match the two timelines. The systems receive no ground truth during inference. We use it afterwards to measure camera motion and score the poses.')
cols(['<b>What counts as a missing pose?</b> A system can skip an image by design. We count the submitted images, tracking states, exported poses and valid GT matches separately. A gap between keyframes alone cannot establish a tracking loss.',
'We score the final trajectory. Later optimization may revise it, so we cannot infer the error a robot would have experienced in real time.'],
['<b>Evaluation settings.</b> We used protocol v1.0.0. The base revisions were 4452a3c for ORB-SLAM3, e6f4e3d for MASt3R-SLAM and 35327ac for VGGT-SLAM.',
'We checked the diagnostic traces against ordinary runs. Equal pose counts can conceal changes in which frames the system selected. Section 7 gives an example.'],space=0)
end()

def equation(x,t,w):
 left=x+24
 text(left,t+16,'RMSE  =',11.8,'R')
 x0=left+51
 rule(x0,t+12,x0+3,t+10)
 rule(x0+3,t+10,x0+6,t+20,l=1.1)
 rule(x0+6,t+20,x0+10,t+1)
 rule(x0+10,t+1,x0+112)
 text(x0+60,t+12,'Σᵢ ‖sRpᵢ + t − qᵢ‖²',11.8,'I',.5)
 rule(x0+16,t+15,x0+104)
 text(x0+60,t+25,'N',10.8,'I',.5)
 text(x+w-2,t+16,'(1)',10,'R',1)
 return t+33
begin(3,'3   Trajectory accuracy and measurement support')
cols(['#3.1   Association and alignment',
'A single camera leaves the scale of a reconstruction unknown. We pair each estimated center <i>pᵢ</i> with the nearest GT center <i>qᵢ</i> within 10 ms. For N pairs we minimize the root mean square error (RMSE) [5].',
equation,
'Each map has its own positive scale <i>s</i>, rotation <i>R</i> and translation <i>t</i>. We require at least four poses, 5 cm of GT span and a second-to-first singular value ratio ≥0.001 for the center cross-covariance. This limits unstable fits.'],
['#3.2   Absolute and relative error',
'For absolute pose error, we measure the distance between aligned centers and the angle between orientations. We fit the full map and, separately, fit only its poses in the first 10 s. The latter measures how far later poses depart from the initial fit.',
'Relative pose error compares motion between poses with the GT motion. We test consecutive estimates, intervals of 0.5, 1, 5 and 10 s and travel distances of 0.5, 1, 1.5 and 2 m. Pairs cannot cross separate maps or known tracking gaps.'])
caption('Table 2','Number of distinct input frames with an exported pose and a GT match. Ranges span five runs. The last column counts frames for which all three systems returned matched poses in the first run.',5)
table(['ETH3D recording','Inputs','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM','Shared'],[[r['sequence'],f"{int(r['frames']):,}"]+[rng(r[m]) for m in models]+[next(a for s,a,b in support if s==r['sequence'])] for r in natural],[151,46,79,90,80,55],17.4,9.7)
cols(['#3.3   Which poses survive?',
'On <i>sofa_shake</i> all five ORB runs remained in initialization for all 500 frames. Position RMSE is undefined. MASt3R and VGGT supplied six and 22 matched poses respectively, which still leaves most input frames unscored.',
'On <i>ceiling_2</i>, ORB position RMSE varied from 7.4 to 33.3 cm. Its smallest error occurred in the run with the fewest matched poses (141). MASt3R scored 11.2–12.0 cm on 78–82 poses and VGGT scored 43.8 cm on 229. Each statistic describes the method’s own output times.'],
['#3.4   Limits of a paired comparison',
'For each recording and repeat index we intersected the three sets of matched frames. Only 21 of 40 intersections contained even one frame. The largest contained three. We also estimated poses on a 10 Hz grid at offsets of 0 and 0.05 s by interpolating positions and rotations within continuous segments.',
'Neither grid yielded a common sample when the two estimates bracketing a time could be at most 0.25 s apart. Allowing 0.50 s gave matches in 15 of 40 comparisons per grid and 1 s gave 22. A ranking would depend heavily on the assumed motion inside these gaps.'])
heading('3.5   A short trajectory can conceal orientation disagreement')
y=para(L,y,U,'The 11 ORB-SLAM3 poses on <i>camera_shake_1</i> span 11.133–11.686 s. After alignment, position RMSE is 1.06 cm and orientation RMSE is 178.25°. Relative rotation RMSE is only 1.33° across the nine consecutive pairs that pass the continuity checks. The short path weakly constrains rotation around its main direction. Relative rotations can agree even when absolute orientations differ sharply. The physical cause remains unclear.',10.7,13.7)
end()

begin(4,'4   Failure classification across systems')
cols(['#4.1   Operational evidence',
'We label a run F01 if the tracker stays in startup and F02 if it first tracks at or after 2 s. F03 requires a loss of at least 0.5 s followed by 0.5 s of confirmed tracking. F04 means the recording ends before recovery is confirmed. Even a loss in the last frame can qualify.',
'Seven of 18 ORB runs with F04 had less than 0.5 s left after loss. All five on <i>camera_shake_3</i> had only 0.37 s left. On <i>ceiling_2</i> the corresponding interval was about 28 s in all five.'],
['#4.2   Geometric evidence',
'Sustained error (F13) begins above 20 cm in position or 10° in orientation. Two or more active samples must span at least 0.5 s. A signal stays active above 70% of its entry threshold. Recovery requires 0.5 s at or below that level.',
'We break the series at missing GT, known tracking gaps or pose gaps over 1 s. F10 flags a relative error above 15 cm or 12° between consecutive supported poses. The error may have accumulated anywhere between them.'])
def matrix(t):
 dx=61;xx=B-5*dx
 for j,(title,count) in enumerate([('F04   Recovery unconfirmed',2),('F13   Sustained pose error',3)]):
  x=xx+j*2*dx
  text(x+count*dx/2,t+10,title,10,'B',.5);rule(x+2,t+15,x+count*dx-2)
 text(L,t+29,'Recording',10,'B')
 for i,v in enumerate(['ORB','MASt3R','ORB','MASt3R','VGGT']):text(xx+dx*(i+.5),t+29,v,9,'B',.5)
 t+=35
 for r in natural:
  text(L,t+12,r['sequence'],9.7)
  for i,(k,m) in enumerate([('F04',0),('F04',1),('F13',0),('F13',1),('F13',2)]):
   v=next(p[k] for p in patterns if p['sequence']==r['sequence'] and p['model']==models[m])
   x=xx+dx*i;box(x+1,t,dx-2,16,(['#ebe9e4','#f7d5bc','#eab18c','#ce7952','#a94223','#762609'] if k=='F04' else ['#ebe9e4','#cfcfcb','#aaa9a3','#777773','#53534e','#22221f'])[v])
   text(x+dx/2,t+11.6,v,9.4,'T',.5,1 if v>=4 else 0)
  t+=17.6
 return t+5
y=matrix(y)
# Display actual times, cropped to the first 15 seconds for legibility.
for j,model in enumerate(models):
 trial=next(r for r in labels if r['sequence']=='einstein_flashlight' and r['model']==model and r['attempt']==0)
 x=L+67; w=U-76
 text(L,y+9,model,8.6,'B')
 box(x,y+2,w,7,'#efece6')
 for event in csvread('flags'):
  if int(event['id'])!=trial['id'] or event['label']!='F13' or event['view']!='global':continue
  lo,hi=float(event['start_s']),min(15,float(event['end_s']))
  if lo<hi:box(x+w*lo/15,y+2,w*(hi-lo)/15,7,[rust,charcoal,'#966219'][j])
 y+=10
for sec in [0,5,10,15]:text(x+w*sec/15,y+9,str(sec)+' s',7.8,'S',.5)
y+=13
caption('Figure 3','Top, runs flagged out of five. Zero includes insufficient evidence. VGGT provides no tracker state. Bottom, F13 intervals during the first 15 s of <i>einstein_flashlight</i> (first run, global fit). Pale regions lack a detection and may lack poses.')
def labelgrid(x,t,w):
 text(x,t+11,'Table 3.   Runs with evidence out of 40.',10.6,'B');t+=18
 colsX=[x+3,x+135,x+164,x+204,x+w-2]
 rule(x,t,x+w,l=.8)
 for j,name in enumerate(['Rule','No start','Late start','Recovered loss','Recovery unconfirmed','Freezing','Scale drift','Scale jump','Rotation drift','Translation drift','Pose divergence','Jitter','Global inconsistency','Sustained error','Spurious motion']):
  if j in (1,5):rule(x,t,x+w,l=.4)
  vals=['Rule','Evidence','ORB','MASt3R','VGGT'] if j==0 else [tags[j-1],name]+[str(total(m,tags[j-1])).replace('NA','—') for m in models]
  for i,v in enumerate(vals):
   text([x+2,x+28,x+160,x+202,x+w-2][i],t+10.2,v,9.25,'B' if not j else 'R',int(i>1))
  t+=13.9
 rule(x,t,x+w,l=.8)
 return para(x,t+5,w,'Each run counts once per rule across maps and alignment views. Dashes indicate unavailable state evidence. Labels may overlap within a run.',9.5,11.6,0)
cols([labelgrid],['#4.3   Shared and distinct outcomes',
'All three systems triggered F13 in every repeat on <i>ceiling_2</i> and <i>einstein_flashlight</i>. MASt3R and VGGT intervals overlapped in all ten comparisons, even using only the global fit. No interval included all three systems under either fit or their union. On the first flashlight run, MASt3R triggered F13 at 0–2.73 s and ORB first did so at 12.42 s.',
'On <i>kidnap_1</i>, ORB recovered in all five runs. MASt3R finished all five without confirmed recovery. On <i>ceiling_2</i>, MASt3R reported tracking on 1,525 of 1,535 frames in its first run despite sustained error.',
'#4.4   Rule sensitivity',
'Raising F13 thresholds to 30 cm and 15° changed the ORB count from 23 to 21. Limiting pose gaps to 0.25 s instead reduced the VGGT count from 25 to 20. All five lost detections were on <i>planar_2</i>. Tighter limits also remove observations.'],13.45,10.65,space=0)
end()

begin(5,'5   Input conditions and failure associations')
cols(['#5.1   Characterizing each sequence',
'We measure 11 conditions without using system outputs. Fast translation starts at 0.6 m/s and fast rotation at 90°/s. Near-pure rotation requires at most 0.05 m/s and at least 20°/s. We interpolate GT over gaps up to 35 ms and measure motion between adjacent images at most 100 ms apart.',
'Low brightness means a normalized mean grayscale intensity of at most 0.22. Low texture requires at most 500 Shi–Tomasi corners per megapixel and 35% occupancy or less in a 4 × 6 grid after resizing to 640 pixels wide.',
'The directional blur proxy combines Laplacian variance ≤0.0003, gradient tensor eigenvalue ratio ≤0.55 and at least 500 corners per megapixel. Directional texture can mimic blur. We also measure lighting changes, dark and bright clipping, rotation-compensated parallax and track survival.'],
['#5.2   Within-recording contrasts',
'We separate the two seconds before a failure from the time it lasts. For the comparisons below we divide each first run into consecutive 2 s windows. A condition requires five measured samples and coverage of at least half the window’s frames. We count it as present if at least 30% of measured samples meet its rule.',
'Within each recording, we subtract the fraction of windows with a tracking failure when the condition is absent from the fraction when it is present. A window counts as a failure if it overlaps F01–F04. We then average the differences over recordings with both conditions represented.',
'We exclude windows with insufficient state evidence. A condition can appear long after a failure begins. These differences describe overlap and cannot establish which condition triggered the failure.'])
keys=['low_brightness','directional_blur_proxy','low_texture','fast_translation','near_pure_rotation']
names=['Low brightness','Directional blur proxy','Low texture','Fast translation','Near-pure rotation']
def estimate(a):
 if not a['paired']:return '—'
 fmt=lambda v:('%+.1f'%(100*v)).replace('-','−')
 return fmt(a['difference'])+('    ['+fmt(a['lower'])+', '+fmt(a['upper'])+']' if a['lower'] is not None else '')
rows=[]
for k,n in zip(keys,names):
 vals=[a for a in contrasts if a['condition']==k and a['axis']=='operational' and a['model']!=models[2]]
 assert vals[0]['paired']==vals[1]['paired']
 rows.append([n,vals[0]['paired']]+[estimate(a) for a in vals])
caption('Table 4','Selected differences in operational failure overlap, in percentage points. Brackets give exploratory 95% percentile intervals from 5,000 scene resamples where five scenes contribute. Dashes denote no paired scenes. VGGT lacks comparable operational states.',6)
table(['Condition','Paired scenes','ORB-SLAM3','MASt3R-SLAM'],rows,[133,81,142,145],18,10.3)
cols(['#5.3   Low brightness across scenes',
'For ORB, 54 of 86 dim windows and 25 of 37 other windows overlapped a failure. The pooled difference was −4.8 percentage points. Giving each of the five paired recordings equal weight reduced it to −1.8 points.',
'On <i>plant_scene_1</i>, four of eleven dim windows and one of two brighter windows overlapped a failure. On <i>sofa_shake</i>, all nine did. On the global lighting sequence none of seven did. Both extremes give zero difference.',
'Low texture had the largest positive ORB contrast shown here. The three individual differences were +64.7, +11.8 and 0 points. The ceiling recording accounts for most of that average.'],
['#5.4   Selective geometric support',
'A 2 s window needs three pose errors from a continuous segment, with gaps of at most 1 s including its edges. Of 132 first-run windows per system, eight were incomplete. ORB qualified in 31, MASt3R in 15 and VGGT in 54.',
'Across five repeats, only four windows in one recording, <i>ceiling_2</i>, qualified for all three systems. Each qualified five times. At 8–10 s all three triggered a geometric rule in every repeat. MASt3R showed sustained error, while VGGT showed scale drift.',
'In the other windows (14–16, 16–18 and 20–22 s), VGGT triggered a geometric rule 15 times, ORB 14 and MASt3R none. A shared window does not imply identical errors or even identical frame times.'],space=0)
end()

begin(6,'6   Controlled changes to the input')
cols(['#6.1   Paired image perturbations',
'We changed one input property at a time. We multiplied RGB values by a constant and rounded, averaged neighboring pixels horizontally to simulate blur, or retained every second, fourth or eighth frame with its original timestamp. Dimming also alters contrast and rounding errors.'],
['#6.2   A scene-dependent response',
'On <i>plant_scene_1</i>, ORB returned poses in all five runs at ×0.90 and none at ×0.80. Both learned systems returned poses at both levels. At ×0.40, ORB still produced 101 matched poses on <i>planar_2</i> and 53 on the global lighting sequence. The plant result gives no universal brightness threshold.'])
caption('Table 5','GT-matched exports, reported as ranges across repeats. Plant and Planar denote plant_scene_1 and planar_2. Single trials are screening measurements. The repeated brightness levels were selected after screening.',5)
titles=['Plant, original','Plant, RGB × 0.90','Plant, RGB × 0.80','Plant, RGB × 0.40','Plant, 13 px blur','Plant, every fourth frame','Planar, RGB × 0.40','Planar, every fourth frame']
table(['Input variant','Runs each','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM'],[[t,len(v[models[0]])]+[rng(v[m]) for m in models] for t,v in zip(titles,perturbations)],[150,65,90,105,91],15.3,9.6,breaks=(4,7))
cols(['#6.3   More exports, larger errors',
'In single runs on <i>planar_2</i>, ORB exported 84 matched poses with 5-pixel blur and 163 with 25-pixel blur. Position RMSE rose from 0.18 cm on one map to 26.50 and 6.78 cm on two separate maps. The tracker marked 164 frames as recently lost under stronger blur. More exports did not imply better localization.'],
['#6.4   Learned-system observations',
'At ×0.80 and ×0.90 on the plant scene, MASt3R matched median fractions of 0.556 and 0.568 across 739 calls per trace. For VGGT, optimization reduced position RMSE in the last local map from 13.6 to 5.2 cm and 13.5 to 4.7 cm using a fixed final alignment. The two traces used different views.'])
heading('6.5   Does tracking return when brightness does?')
photos([(plant,190,'(a)  Before, 7.00 s',1),(plant,455,'(b)  RGB × 0.60, 16.77 s',.6),(plant,590,'(c)  Restored, 21.75 s',1)])
for a,b,t,k in [(0,9.5845,'Initializing',.84),(9.5845,14.7454,'Tracking',.08),(14.7454,27.2421,'No confirmed recovery',.48)]:
 x=L+U*a/27.2421;w=U*(b-a)/27.2421;box(x,y+17,w-1,18,dict(zip([.84,.08,.48],['#d4d1c9',charcoal,rust]))[k]);text(x+w/2,y+29,t,8.5,'T',.5,int(k<.55))
box(L+U*14/27.2421,y+12,U*6/27.2421,2,rust);text(L+U*17/27.2421,y+8,'Attenuation, 14–20 s',8.5,'B',.5,rust)
for a,t in [(0,'0 s'),(9.5845,'9.58'),(14.7454,'14.75'),(20,'20'),(27.2421,'27.24 s')]:text(L+U*a/27.2421,y+46,t,8.6,'R',0 if a==0 else 1 if a>27 else .5)
y+=53
caption('Figure 4','ORB-SLAM3 on plant_scene_1 [1]. Without dimming, four of five runs lost tracking near 15 s and all four resumed tracking by 17.26 s. The fifth kept tracking through that interval. With dimming, all five lost tracking at 14.75 s and stayed in initialization for all 197 frames after restoration. The original recording already challenged the tracker. Dimming chiefly affected its ability to recover. In that final period MASt3R and VGGT supplied four and twelve scorable poses per run, respectively. The middle image reproduces the applied intensity change.',0)
end()

begin(7,'7   Case study of an initialization failure')
cols(['#7.1   From features to a map',
'Why did ORB-SLAM3 fail to start when the entire recording was dimmed? We traced one extra run at each level. The system can select a reference image with more than 100 features. A later image must supply at least 100 matches to that reference or the system clears it [6].',
'At ×0.80, 715 of 740 frames had over 100 features. Yet 347 of 363 attempts had fewer than 100 matches. Of the remaining 16, thirteen failed the point-count or ambiguity checks and three failed the parallax check.'],
['#7.2   The two-view decision',
'Both traces used the fundamental matrix for all reconstruction attempts. With N inliers, the best pose must retain at least max(50, floor(0.9 N)) valid points. A second pose retaining over 70% of that count makes the result ambiguous. The parallax statistic, based on the angle between viewing rays, must exceed 1° [6].',
'At ×0.90, frame 509 supplied enough matches but too little parallax. ORB kept frame 508 as the reference for frame 510. At ×0.80, frame 509 failed the match test and cleared the reference.'])
photos([(plant,i,f'Frame {i}    /    {key[j]["timestamp"]-4519.525822878:.3f} s',1) for j,i in enumerate([508,509,510])])
caption('Figure 5','Three consecutive original frames of plant_scene_1 [1]. Indices are zero-based. The adjacent views look similar, but their matching outcomes change which pair can be tested next.',7)
caption('Table 6','Native measurements and inferred reference decisions. The log contains readiness, features and match counts. Reference identity follows the pinned control flow [6]. No match was attempted at frame 510 in the darker trace.',4)
table(['Frame','RGB × 0.80','RGB × 0.90'],[['508','619 features. Select reference.','740 features. Select reference.'],['509','79 matches. Clear reference.','111 matches. Keep reference at 0.550°.'],['510','645 features. Select new reference.','101 matches. Initialize at 1.156°.']],[52,207,242],16.7,9.8,left=(0,1,2))
def scatter(x,t,w):
 xx=x+30;yy=t+157
 X=lambda a:xx+(w-39)*a/200
 Y=lambda a:yy-132*a/200
 for u in range(0,201,50):
  rule(X(u),yy,X(u),Y(200),.83,.45);rule(xx,Y(u),X(200),Y(u),.83,.45)
  text(X(u),yy+11,u,8,'S',.5);text(xx-5,Y(u)+2,u,8,'S',1)
 text(xx,t+11,'Matches at ×0.90',8.5,'T');text(X(100),yy+25,'Matches at ×0.80',8.5,'T',.5)
 rule(xx,yy,X(200),Y(200),.33,.65)
 c.setDash(2,2);rule(X(100),yy,X(100),Y(200),rust);rule(xx,Y(100),X(200),Y(100),rust);c.setDash()
 for a in paired:
  if not (a['dark']<100<=a['light']):point(X(a['dark']),Y(a['light']),1.65,'#59574f')
 for a in paired:
  if a['dark']<100<=a['light']:point(X(a['dark']),Y(a['light']),3.0,rust,1)
 return para(x,yy+33,w,'<b>Figure 6.</b> Each point is one paired attempt. The diagonal marks equal counts. Rust circles cross 100 only in the brighter run. Dashed lines mark the two thresholds.',9.3,11.5,0)
cols([scatter],['#7.3   Comparing the same pairs',
'At ×0.90, frame 510 had 91 inlier matches. The four possible poses retained 0, 89, 0 and 9 points. The winner exceeded the 81-point minimum. Eighty matches survived the final triangulation check.',
'We compared 131 adjacent image pairs for which both traces indicated the same reference and a matching attempt through frame 510. The brighter trace had more matches on 117 pairs, with a median gain of nine across all pairs. Six crossed 100 only at ×0.90, four passed at both levels and 121 failed at both.',
'The diagnostic runs reproduced the tracking states and pose counts. The brighter run selected different output frames from its ordinary counterpart. The precise decision sequence applies to this trace.'],14,10.88,space=0)
end()

begin(8,'8   Discussion and conclusion')
cols(['#8.1   When a successful start is wrong',
'Would accepting more image pairs improve initialization? A useful start also requires physically plausible motion. We rendered a plane for 180 frames with identical camera rotations in three tests. Only the prescribed translation changed.',
'In the rotation-only test, an instrumented ORB run accepted a nonzero translation direction with 554 inliers and 1.119° of estimated parallax. The simulated camera center never moved, so true parallax was zero. The position fit correctly declined to assign a score.'],
['#8.2   What the controls establish',
'MASt3R supplied one pose per control. VGGT selected only one frame in each of the two low-motion cases, so neither formed a submap. The larger translation permitted a seven-pose VGGT output. These are distinct responses to the same rendered inputs.',
'This result concerns a single rendered plane. Rendering artifacts and the choice of geometric model could affect the outcome. An evaluation based solely on successful starts would reward an incorrect translation estimate here.'])
caption('Table 7','Planar motion controls, one baseline attempt per cell. Span is the GT center span. Parallax is the median angle between adjacent views of the sampled plane. Entries count GT-matched exports. Both “no submap” attempts fall outside Table 1.',5)
table(['Motion','Span (cm)','Parallax','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM'],[[s,f"{a['span_m']*100:.2f}",f"{a['median_deg']:.4f}°"]+[a[m] for m in models] for s,a in zip(['Rotation only','Small translation','Larger translation'],controls)],[113,66,64,82,96,80],16.5,9.6)
cols(['#8.3   What changed under dimming?',
'Tracking loss near 15 s was common even in the original plant recording. Counting losses alone gives a difference of just one run. The distinction becomes clear after the disturbance. All four original losses ended in recovery. None of the five losses under dimming did, despite another 7.24 s at normal brightness.',
'The initialization trace answers a separate question. When the entire recording was darker, ORB still found features in most images but rarely matched enough of them to attempt reconstruction.'],
['#8.4   How far the results extend',
'The learned systems returned poses on the darker plant recording. They selected different frames, so these observations cannot establish which system was more accurate. The repeated tests measure consistency on one scene. Digital dimming also changes contrast and cannot reproduce all effects of low light.',
'All recordings come from one dataset. The failure rules await independent validation. Sparse estimates can hide overlap, and a final trajectory may include corrections made after the camera moved on.'],12.8,10.4,space=3)
heading('8.5   Conclusion')
y=para(L,y,U,'The same scenes challenged all three systems, but their errors coincided only in part. On the two recordings that consistently troubled all three, sustained errors overlapped in every repeat for MASt3R-SLAM and VGGT-SLAM, yet never for all three together. On the plant recording, dimming six seconds of video turned a brief interruption into a loss of tracking that lasted to the end. Reporting pose coverage and recovery time alongside trajectory error makes this difference visible.',10.8,13.35,7)
heading('References')
refs=[
('T. Schöps, T. Sattler and M. Pollefeys. BAD SLAM: Bundle Adjusted Direct RGB-D SLAM. CVPR, 2019. ETH3D SLAM training data.','https://www.eth3d.net/slam_datasets'),
('C. Campos et al. ORB-SLAM3: An Accurate Open-Source Library for Visual, Visual-Inertial, and Multimap SLAM. IEEE Transactions on Robotics 37(6), 2021.','https://arxiv.org/abs/2007.11898'),
('R. Murai, E. Dexheimer and A. J. Davison. MASt3R-SLAM: Real-Time Dense SLAM with 3D Reconstruction Priors. CVPR, 2025.','https://arxiv.org/abs/2412.12392'),
('D. Maggio and L. Carlone. VGGT-SLAM 2.0: Real time Dense Feed-forward Scene Reconstruction. arXiv:2601.19887, 2026.','https://arxiv.org/abs/2601.19887'),
('S. Umeyama. Least-squares estimation of transformation parameters between two point patterns. IEEE TPAMI 13(4), 376–380, 1991.','https://doi.org/10.1109/34.88573'),
('UZ-SLAMLab. ORB_SLAM3, revision 4452a3c. Tracking.cc, lines 2448–2600, and TwoViewReconstruction.cc, lines 476–565.','https://github.com/UZ-SLAMLab/ORB_SLAM3/tree/4452a3c/src')]
for i,(s,url) in enumerate(refs,1):
 a=y;text(L,y+8,'['+str(i)+']',8.9,'B')
 y=para(L+17,y,U-17,s,9.1,10.6,3,0);c.linkURL(url,(L,H-y+2,B,H-a),relative=0,thickness=0)
y+=3;rule(L,y,B,g=.35);y+=5
y=para(L,y,U,'ETH3D images and adaptations [1] © ETH3D contributors, CC BY-NC-SA 4.0. Figure 4 reproduces digital dimming in the middle panel. Code and data at <a href="https://github.com/rayanesebti/slam-study"><u>github.com/rayanesebti/slam-study</u></a>.',8.9,10.5,0)
end()
c.save()
