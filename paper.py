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
W,H=A4
L=47;B=W-L;U=B-L;gap=18;C=(U-gap)/2;D2=B-C
for name,style in zip('RBIX',['Regular','Bold','Italic','BoldItalic']):
 pm.registerFont(TTFont(name,'fonts/serif/LiberationSerif-'+style+'.ttf'))
for name,style in zip('ST',['400Regular','700Bold']):
 pm.registerFont(TTFont(name,'fonts/inter/Inter_'+style+'.ttf'))
pm.registerFontFamily('R',normal='R',bold='B',italic='I',boldItalic='X')
c=Canvas('SLAM_report.pdf',pagesize=A4,invariant=1)
c.setTitle('Limits of monocular SLAM: A failure-cause benchmark')
c.setAuthor('Rayane Sebti')
c.setCreator('VAMR research report')
c.setSubject('Comparative failure analysis of ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0 on ETH3D')
def text(x,t,s,z=10,f='R',a=0,g=0):
 s=str(s);w=pm.stringWidth(s,f,z);x-=a*w
 assert x>=0 and x+w<=W,(s,x,w)
 c.setFillGray(g);c.setFont(f,z);c.drawString(x,H-t,s)
def rule(x,t,u,v=None,g=0,l=.55):
 c.setStrokeGray(g);c.setLineWidth(l);c.line(x,H-t,u,H-(t if v==None else v))
def box(x,t,w,h,g=0):
 c.setFillGray(g);c.rect(x,H-t-h,w,h,fill=1,stroke=0)
def point(x,t,r=2,g=0,edge=0):
 c.setFillGray(g);c.setStrokeGray(0);c.setLineWidth(.8);c.circle(x,H-t,r,fill=1,stroke=edge)
def para(x,t,w,s,z=10.65,lead=13.55,after=6,align=4,indent=0):
 p=Paragraph(s,ParagraphStyle('body',fontName='R',fontSize=z,leading=lead,alignment=align,firstLineIndent=indent,splitLongWords=False))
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
  im=Image.open(f'images/{s}_{j}.png').convert('RGB')
  if m!=1:im=Image.fromarray(np.rint(np.array(im)*m).astype('uint8'))
  x=L+i*(w+5);c.drawImage(ImageReader(im.convert('L')),x,H-y-h,w,h)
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
text(W/2,137,'ETH Zürich     ·     Vision Algorithms for Mobile Robotics     ·     December 2026',10,'R',.5)
rule(L,151,B,l=.75)
y=163
y=para(L+15,y,U-30,'<b>Abstract.</b> Absolute trajectory error describes the poses a system returns. It can conceal long periods without localization. We compare ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0 on 11 ETH3D recordings and controlled variants. We separate pose availability, tracking state and geometric accuracy, then relate failure intervals to independently measured input conditions. The main comparison covers eight recordings with five runs per system. All three systems showed sustained pose error in every repeat on two recordings. On two further recordings, which tracker recovered depended on the scene. In a controlled brightness test, ORB-SLAM3 returned poses in five of five runs at 90% intensity and none at 80%. A diagnostic trace localized the rejected attempts to the matching and two-view reconstruction stages. Sparse overlap between estimated trajectories limits direct accuracy comparisons.',10.65,13.45,11)
rule(L,y,B,l=.55);y+=14
photos([('camera_shake_3',138,'(a)  camera_shake_3',1),('ceiling_2',1350,'(b)  ceiling_2',1),(plant,509,'(c)  plant_scene_1',1)])
caption('Figure 1','Three inputs from ETH3D [1]. These recordings illustrate recovery after rapid camera motion, sustained error during reported tracking and a controlled change in image intensity. Images are printed in grayscale. The systems received RGB.')
cols(['#1   Introduction',
'Monocular simultaneous localization and mapping (SLAM) estimates camera motion and scene structure from a single camera. When localization stops, the trajectory score can improve simply because difficult frames disappear. The reverse problem also occurs. A tracker may report a pose throughout a sequence even as the map diverges from the true camera motion.',
'These two cases require different evidence. We ask when each system supplies an estimate, how its reported trajectory agrees with ground truth, and whether failures coincide with particular image or motion conditions. We then examine a controlled failure at the level of the decisions made by one implementation.',
'Consider a run that returns only the last half-second of motion. Its position error could be a centimeter. Another system might return estimates throughout the sequence and score worse. Without timing and support, the two errors answer different questions.'],
['#1.1   Scope and contribution',
'We study a feature-based method and two learned systems using the same ordered images. The systems choose their own keyframes. Our evaluation preserves those choices. Our benchmark combines time-stamped state logs, per-map pose errors, scene measurements and diagnostic traces. A failure can receive several labels when the evidence supports different descriptions.',
'The study comprises 247 benchmark runs and 27 diagnostic runs on one dataset and its variants. Repeated executions quantify variation on the same inputs. They cannot establish a general difference between classical and learned SLAM.',
'We distinguish what failed from what might explain it. An image condition can coincide with a failure by chance. A controlled change tests sensitivity to that input. A trace can then identify which decision rejected an estimate.'],space=0)
end()

begin(2,'2   Experimental design')
cols(['#2.1   Systems and inputs',
'<b>ORB-SLAM3</b> [2] uses calibrated monocular images, sparse ORB features and a map of triangulated points. We retained the native extractor settings and source cadence. Tracking logs expose initialization, loss and recovery.',
'<b>MASt3R-SLAM</b> [3] uses learned correspondences. For the repeated benchmark we supplied calibration and used 384-pixel processing with a 512-keyframe buffer. Tracking and relocalization are observed separately from final pose accuracy.',
'<b>VGGT-SLAM 2.0</b> [4] estimates intrinsics from images. The selected configuration uses a 50-pixel flow threshold and up to 16 new views plus one overlapping view per full submap. Its exported poses do not provide an equivalent tracker state.'],
['#2.2   Experimental units',
'Three sequences served for development. We used <i>desk_3</i>, <i>camera_shake_1</i> and <i>ceiling_1</i>. We froze the evaluation protocol before running eight further recordings. One trial is one execution of one system on a specified input and configuration. A validated trial may have no valid poses.',
'For each of the eight recordings we requested seeds 0–4 for each system. The two learned runners seeded Python, NumPy and PyTorch. Worker scheduling and CUDA determinism were unverified. ORB-SLAM3 has no seed control here, so its indices denote repeated attempts.',
'We selected perturbations for follow-up after screening. Diagnostic runs record internal decisions and remain separate from the primary comparisons.'])
caption('Table 1','Validated trials by cohort. The eight natural recordings in the repeated comparison contribute 8 × 3 × 5 = 120 trials. Two additional synthetic VGGT-SLAM attempts selected one view each and could not form a submap.',5)
table(['Cohort','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM','Total'],[['Development',3,3,3,9],['Repeated natural recordings',40,40,40,120],['Perturbations and repeat tests',37,37,37,111],['Synthetic controls',3,3,1,7],['Benchmark subtotal',83,83,81,247],['Instrumented diagnostics',9,9,9,27],['All validated trials',92,92,90,274]],[171,91,103,91,45],16.7,9.8,strong=(5,7),breaks=(5,7))
heading('2.3   Independent measurements on a common clock')
for i,(a,b,d) in enumerate([('Images, calibration, GT','Measure input conditions','Exposure windows'),('Images, model settings','Run SLAM and evaluate poses','Failure intervals')]):
 for j,s in enumerate([a,b,d]):
  x=L+j*177;w=147
  for off in [0,25]:rule(x,y+off,x+w,g=.16)
  for side in [x,x+w]:rule(side,y,side,y+25,g=.16)
  text(x+w/2,y+16,s,9.7,'B',.5)
  if j<2:
   rule(x+w+4,y+12.5,x+172)
   for o in [-3,3]:rule(x+167,y+12.5+o,x+172,y+12.5)
 y+=31
caption('Figure 2','Source frame IDs and timestamps join the branches. Ground truth (GT) enters the lower branch only after inference. Internal frame selection is native to each method. A missing optional keyframe alone cannot establish loss.')
cols(['<b>Measurement policy.</b> We preserve input order and distinguish submitted frames, tracker states, exported poses and GT matches. Independent maps keep separate coordinate systems.',
'The trajectory comparison uses final optimized poses. A later correction can change an earlier pose. Final error therefore cannot establish what the system knew at the instant of acquisition.'],
['<b>Revisions.</b> We use protocol v1.0.0, profile 0803a2deece3. The source revisions are 4452a3c for ORB, e6f4e3d for MASt3R and 35327ac for VGGT. The archive records local changes.',
'We compare instrumented and benchmark logs before interpreting a decision. Identical output counts need not imply identical frame choices or equivalent trajectories.'],space=0)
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
'We associate each exported camera-to-world pose with the nearest GT time within 10 ms. Let <i>pᵢ</i> be the estimated center and <i>qᵢ</i> the corresponding GT center. A proper similarity fit [5] minimizes the mean squared residual over the N matched centers in one map.',
equation,
'We fit positive scale <i>s</i>, proper rotation <i>R</i> and translation <i>t</i> per map. We require at least four poses, 5 cm of GT span and a second-to-first cross-covariance singular value ratio of at least 0.001.'],
['#3.2   Absolute and relative error',
'We measure absolute pose error (APE) by center distance and the angle of the residual rotation after fitting. The global fit uses the full map. A second fit restricted to the first 10 s tests how errors develop relative to an early reference, where data permit.',
'Relative pose error (RPE) compares estimated motion between two poses with the corresponding GT increment. We use consecutive poses, time horizons of 0.5, 1, 5 and 10 s, and distances of 0.5, 1, 1.5 and 2 m. Pairs cannot bridge tracking gaps or independent maps.'])
caption('Table 2','GT-matched exports per recording. Entries give the minimum and maximum across five attempts, or a single value for constant counts. The final column counts exact source frames shared by all three systems on the first attempt.',5)
table(['ETH3D recording','Inputs','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM','Shared'],[[r['sequence'],f"{int(r['frames']):,}"]+[rng(r[m]) for m in models]+[next(a for s,a,b in support if s==r['sequence'])] for r in natural],[151,46,79,90,80,55],17.4,9.7)
cols(['#3.3   Which poses survive?',
'On <i>sofa_shake</i> all five ORB runs remained in initialization for all 500 frames. Position RMSE is undefined. MASt3R and VGGT supplied six and 22 matched poses respectively, which still leaves most input frames unscored.',
'On <i>ceiling_2</i>, ORB position RMSE varied from 7.4 to 33.3 cm. Its smallest error occurred in the run with the fewest matched poses (141). MASt3R scored 11.2–12.0 cm on 78–82 poses and VGGT scored 43.8 cm on 229. Each statistic describes the method’s own output times.'],
['#3.4   Limits of a paired comparison',
'Only 21 of 40 natural recording–attempt combinations had any exact three-way matches. At most three were available in a map combination. We also sampled a 10 Hz grid at offsets of 0 and 0.05 s, interpolating centers linearly and rotations by spherical interpolation within supported segments.',
'Neither phase produced a three-way sample with a 0.25 s pose bracket cap. A 0.50 s cap admitted samples in 15 combinations per phase and a 1 s cap in 22. The comparison would depend on interpolation over unobserved motion. We withhold an accuracy ranking.'])
heading('3.5   A short trajectory can conceal orientation disagreement')
y=para(L,y,U,'The development run of ORB-SLAM3 on <i>camera_shake_1</i> illustrates the problem. Its 11 exports spanned only 11.133–11.686 s. The global fit gave 1.06 cm position RMSE and 178.25° orientation RMSE, yet consecutive relative rotations disagreed by only 1.37° RMSE. The centers weakly constrain the transverse direction. An orientation-only fit reduced the angular error at the expense of center agreement. The coordinate audit found no convention error. The mechanism remains unresolved.',10.7,13.7)
end()

begin(4,'4   Failure classification across systems')
cols(['#4.1   Operational evidence',
'We identify failure to initialize when all states remain at startup. A first tracking sample at least 2 s after the start counts as delayed initialization. A recovered loss lasts at least 0.5 s and ends with 0.5 s of confirmed tracking. Loss without confirmed recovery by the last frame is right-censored. Later recovery remains possible.',
'The native trackers expose operational states. For VGGT, the absence of these signals prevents classification under F01–F04. We score its geometry wherever the pose stream permits.'],
['#4.2   Geometric evidence',
'For sustained inaccuracy (F13), position error must exceed 20 cm or orientation error 10°. Values above 70% of the entry threshold sustain an episode. At least two active samples must span 0.5 s in one segment. A 0.5 s low interval confirms recovery. Missing evidence censors observation.',
'The scale drift proxy uses 2 s local fits with RMSE ≤5 cm and absolute log-scale slope above ln(1.2)/2 per second. F10 brackets relative error above 15 cm or 12° between successive supported poses.'])
def matrix(t):
 dx=61;xx=B-5*dx
 for j,(title,count) in enumerate([('F04   Unrecovered loss',2),('F13   Sustained pose error',3)]):
  x=xx+j*2*dx
  text(x+count*dx/2,t+10,title,10,'B',.5);rule(x+2,t+15,x+count*dx-2)
 text(L,t+29,'Recording',10,'B')
 for i,v in enumerate(['ORB','MASt3R','ORB','MASt3R','VGGT']):text(xx+dx*(i+.5),t+29,v,9,'B',.5)
 t+=35
 for r in natural:
  text(L,t+12,r['sequence'],9.7)
  for i,(k,m) in enumerate([('F04',0),('F04',1),('F13',0),('F13',1),('F13',2)]):
   v=next(p[k] for p in patterns if p['sequence']==r['sequence'] and p['model']==models[m])
   x=xx+dx*i;box(x+1,t,dx-2,16,[.943,.79,.68,.5,.32,.115][v])
   text(x+dx/2,t+11.6,v,9.4,'T',.5,1 if v>=3 else 0)
  t+=17.6
 return t+5
y=matrix(y)
caption('Figure 3','Number of runs with each label out of five. A dark cell means all five runs triggered the rule. Zero means no positive detection, including cases with insufficient support. A common label need not occur at the same instant.')
def labelgrid(x,t,w):
 text(x,t+11,'Table 3.   Runs with evidence out of 40.',10.6,'B');t+=18
 colsX=[x+3,x+135,x+164,x+204,x+w-2]
 rule(x,t,x+w,l=.8)
 for j,name in enumerate(['Rule','No start','Late start','Recovered loss','Unrecovered loss','Freezing','Scale drift','Scale jump','Rotation drift','Translation drift','Pose divergence','Jitter','Global inconsistency','Sustained error','Spurious motion']):
  if j in (1,5):rule(x,t,x+w,l=.4)
  vals=['Rule','Evidence','ORB','MASt3R','VGGT'] if j==0 else [tags[j-1],name]+[str(total(m,tags[j-1])).replace('NA','—') for m in models]
  for i,v in enumerate(vals):
   text([x+2,x+28,x+160,x+202,x+w-2][i],t+10.2,v,9.25,'B' if not j else 'R',int(i>1))
  t+=13.9
 rule(x,t,x+w,l=.8)
 return para(x,t+5,w,'Each run counts once per rule across maps and alignment views. Dashes indicate unavailable state evidence. Labels may overlap within a run.',9.5,11.6,0)
cols([labelgrid],['#4.3   Shared and distinct outcomes',
'On <i>ceiling_2</i> and <i>einstein_flashlight</i> every system triggered F13 in every repeat. In the first ceiling run, MASt3R reported tracking in 1,525 of 1,535 frames. Tracking state alone would have missed the geometric error.',
'On <i>camera_shake_3</i>, MASt3R recovered in every run while ORB ended each run without confirmed recovery. On <i>kidnap_1</i> the pattern reversed. Both trackers ended without recovery on <i>einstein_flashlight</i>.',
'#4.4   Rule sensitivity',
'Of 333 first-attempt evidence records, 168 retained label and timing under the assigned sensitivity probes. Another 25 shifted timing and 140 were label-sensitive. Records may overlap across maps and alignment views. They cannot be counted as independent physical failures. Independent blinded validation remains pending.'],13.8,10.9,space=0)
end()

begin(5,'5   Input conditions and failure associations')
cols(['#5.1   Characterizing each sequence',
'We compute 11 condition flags independently of the SLAM outputs. Fast translation starts at 0.6 m/s and fast rotation at 90°/s. Near-pure rotation combines a speed of at most 0.05 m/s with at least 20°/s. We derive velocities from adjacent GT poses and leave long gaps unobserved.',
'Low brightness means a normalized mean grayscale intensity of at most 0.22. Low texture requires at most 500 Shi–Tomasi corners per megapixel and 35% occupancy or less in a 4 × 6 grid after resizing to 640 pixels wide.',
'The directional blur proxy combines Laplacian variance ≤0.0003, gradient tensor eigenvalue ratio ≤0.55 and at least 500 corners per megapixel. Directional texture can mimic blur. We also measure lighting changes, dark and bright clipping, rotation-compensated parallax and track survival.'],
['#5.2   Within-recording contrasts',
'We examine the two seconds before onset separately from the failure itself. For each recording we divide the first attempt into nonoverlapping 2 s windows. A condition needs at least five measurements and 50% support. Exposure requires at least 30% positive samples among supported observations.',
'For each eligible scene, we compute the fraction of exposed windows overlapping an operational failure and subtract the same fraction among unexposed windows. We average these differences across scenes with both exposure states, giving each scene equal weight.',
'A positive value means greater overlap during exposure. A long failure may overlap conditions that began after the loss. These contrasts measure co-occurrence and cannot establish what initiated a failure.'])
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
'For ORB, 54 of 86 dim windows and 25 of 37 other windows overlapped a failure. The pooled difference of −4.8 points becomes −1.8 after pairing by scene. Both trackers’ blur estimates are positive, but both intervals include zero.',
'On <i>plant_scene_1</i>, four of eleven dim windows and one of two other windows overlapped an ORB failure. On <i>sofa_shake</i>, all nine windows did. Zero contrast can therefore describe uniform failure as easily as uniform success.',
'The opposite signs for fast translation and low texture rest on three scenes each. The data do not establish a systematic advantage for either tracker.'],
['#5.4   Selective geometric support',
'A geometric comparison requires at least three finite pose-error samples in a supported segment, with gaps no larger than 1 s including the window edges. Operational comparisons use known tracker states. They have different denominators.',
'Of 132 brightness windows, only 31, 15 and 54 supported geometric evaluation for ORB, MASt3R and VGGT respectively. Only two, one and three scenes supplied both exposure states. The periods when localization failed can be precisely those for which geometry is missing.',
'We therefore use the observational labels to propose tests. Changing the input on a fixed recording provides a different source of evidence.'],space=0)
end()

begin(6,'6   Controlled changes to the input')
cols(['#6.1   Paired image perturbations',
'We apply one change at a time. Digital attenuation multiplies RGB values before rounding. Horizontal box blur averages adjacent pixels in a row. Subsampling retains every fourth frame at its original time. These tests preserve the scene and underlying path. Attenuation modifies contrast and quantization together.'],
['#6.2   A scene-dependent response',
'On <i>plant_scene_1</i>, ORB returned poses in every run at ×0.90 and in none at ×0.80. Both learned systems still returned poses. At ×0.40 on <i>planar_2</i>, ORB returned 101 poses in one trial. The response depends on the scene. We compare counts within methods because each system chooses its own output times.'])
caption('Table 5','GT-matched exports, reported as ranges across repeats. Plant and Planar denote plant_scene_1 and planar_2. Single trials are screening measurements. The repeated brightness levels were selected after screening.',5)
titles=['Plant, original','Plant, RGB × 0.90','Plant, RGB × 0.80','Plant, RGB × 0.40','Plant, 13 px blur','Plant, every fourth frame','Planar, RGB × 0.40','Planar, every fourth frame']
table(['Input variant','Runs each','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM'],[[t,len(v[models[0]])]+[rng(v[m]) for m in models] for t,v in zip(titles,perturbations)],[150,65,90,105,91],15.3,9.6,breaks=(4,7))
cols(['#6.3   More exports, larger errors',
'On <i>planar_2</i>, increasing horizontal blur from 5 to 25 pixels raised the ORB count from 84 to 163 in single runs. The 5-pixel run used one map with 0.18 cm position RMSE. The 25-pixel run had 164 frames marked recently lost and two maps with errors of 26.50 and 6.78 cm. Counting poses alone reverses the impression given by the map and error records.'],
['#6.4   Learned-system observations',
'At ×0.80 and ×0.90, MASt3R recorded 739 usable local calls each, with median native match fractions of 0.556 and 0.568. In VGGT’s final submap, registered-to-optimized RMSE fell from 13.6 to 5.2 cm and from 13.5 to 4.7 cm under each run’s fixed final alignment. The views differ. These stage measurements do not rank the methods.'])
heading('6.5   Does tracking return when brightness does?')
photos([(plant,190,'(a)  Before, 7.00 s',1),(plant,455,'(b)  RGB × 0.60, 16.77 s',.6),(plant,590,'(c)  Restored, 21.75 s',1)])
for a,b,t,k in [(0,9.5845,'Initializing',.84),(9.5845,14.7454,'Tracking',.08),(14.7454,27.2421,'No confirmed recovery',.48)]:
 x=L+U*a/27.2421;w=U*(b-a)/27.2421;box(x,y+17,w-1,18,k);text(x+w/2,y+29,t,8.5,'T',.5,int(k<.55))
box(L+U*14/27.2421,y+12,U*6/27.2421,2);text(L+U*17/27.2421,y+8,'Attenuation, 14–20 s',8.5,'B',.5)
for a,t in [(0,'0 s'),(9.5845,'9.58'),(14.7454,'14.75'),(20,'20'),(27.2421,'27.24 s')]:text(L+U*a/27.2421,y+46,t,8.6,'R',0 if a==0 else 1 if a>27 else .5)
y+=53
caption('Figure 4','A separate test on plant_scene_1 [1]. The middle frame reproduces the digital attenuation. In all five ORB runs, loss began at 14.75 s. All 197 frames after restoration remained in initialization. MASt3R reported tracking throughout that suffix with four supported poses per run. VGGT supplied 12. Neither count establishes continuous accuracy.',0)
end()

begin(7,'7   Case study of an initialization failure')
cols(['#7.1   From features to a map',
'Why did ORB-SLAM3 fail to start on the darker input? We traced one additional execution at each intensity. An image with more than 100 features can become the initialization reference. A later image must yield at least 100 matches. Falling short clears the reference [6].',
'At ×0.80, 715 of 740 frames exceeded 100 features. Yet 347 of 363 matching attempts failed the correspondence test. Thirteen more failed the valid-point or ambiguity test and three failed the parallax test. None initialized.'],
['#7.2   The two-view decision',
'All two-view reconstructions in these traces used the fundamental matrix. Given N inliers, the best pose candidate must retain at least max(50, floor(0.9 N)) valid points. No second candidate may exceed 70% of that best count. The native parallax statistic must exceed 1° [6].',
'At ×0.90, frame 509 passed the match test. Although parallax was too small, the reference remained available for frame 510. At ×0.80 the failed match test forced reference selection to start again.'])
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
 c.setDash(2,2);rule(X(100),yy,X(100),Y(200),.24);rule(xx,Y(100),X(200),Y(100),.24);c.setDash()
 for a in paired:
  if not (a['dark']<100<=a['light']):point(X(a['dark']),Y(a['light']),1.65,.28)
 for a in paired:
  if a['dark']<100<=a['light']:point(X(a['dark']),Y(a['light']),2.5,1,1)
 return para(x,yy+33,w,'<b>Figure 6.</b> Each point is one paired attempt. The diagonal marks equal counts. Open circles cross 100 only in the brighter run. Dashed lines mark the two thresholds.',9.3,11.5,0)
cols([scatter],['#7.3   Comparing the same pairs',
'At frame 510 the brighter run had 91 inliers. The four pose candidates retained 0, 89, 0 and 9 points. The winner cleared the 81-point minimum. Eighty matches survived the finite triangulation mask.',
'We paired simultaneous attempts where both previous images had more than 100 features and readiness was false, suggesting a common adjacent reference. Of 131 pairs, 117 yielded more matches at ×0.90. The median gain was nine. Six passed only at ×0.90, four passed at both and 121 passed at neither.',
'The traces agreed with baseline states and export counts, but the brighter export IDs differed. The specific path is evidence from this trace. Pair selection itself depends on brightness.'],14,10.88,space=0)
end()

begin(8,'8   Discussion and conclusions')
cols(['#8.1   When a successful start is wrong',
'The preceding case suggests that relaxing the match threshold could admit more candidate pairs. A second question is whether the resulting translation would be physically meaningful. We tested three 180-frame planar renders with identical camera rotations and different center motions.',
'In the pure rotation control, an instrumented ORB run accepted a nonzero translation direction with 554 fundamental inliers and 1.119° reported parallax. The analytic GT has zero translation and zero geometric parallax. The position fit abstained, as intended.'],
['#8.2   What the controls establish',
'MASt3R supplied one pose per control. VGGT selected only one frame in each of the two low-motion cases, so neither formed a submap. The larger translation permitted a seven-pose VGGT output. These are distinct responses to the same rendered inputs.',
'The control isolates the prescribed motion on one plane. Rendering, two-view model selection and planarity may all affect the outcome. The result illustrates why counting successful initializations alone would reward a physically inconsistent start.'])
caption('Table 7','Planar motion controls, one baseline attempt per cell. Span is the GT center span. Parallax is the median angle between adjacent views of the sampled plane. Entries count GT-matched exports. Both “no submap” attempts fall outside Table 1.',5)
table(['Motion','Span (cm)','Parallax','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM'],[[s,f"{a['span_m']*100:.2f}",f"{a['median_deg']:.4f}°"]+[a[m] for m in models] for s,a in zip(['Rotation only','Small translation','Larger translation'],controls)],[113,66,64,82,96,80],16.5,9.6)
cols(['#8.3   Research priorities',
'We rank the following questions by how strongly they limit interpretation across systems.',
'<b>1. Can the system detect inaccurate tracking?</b> The ceiling sequence exposed sustained error during reported tracking. Record first-available and revised poses on the same clock. Test whether confidence predicts error before later optimization.',
'<b>2. When is recovery complete?</b> Opposite outcomes on two recordings motivate a common test that requires both resumed delivery and accurate poses. Log rejected views and buffering delays.',
'<b>3. Which pairs yield a valid start?</b> Hold reference IDs fixed while varying the match test. Measure subsequent trajectory quality and false starts as well as initialization rate.'],
['#8.4   Limits of the evidence',
'The strongest shared result is sustained inaccuracy on two recordings across all methods and repeats. Recovery depended on the scene and method. The controlled brightness transition was reproducible on one recording. Digital scaling does not reproduce exposure control or camera noise.',
'All eleven recordings come from ETH3D. We did not annotate dynamic objects. Threshold sensitivity, selective timing and the absence of independent manual validation limit conclusions about prevalence and cause.',
'#Reproducibility',
'The <a href="https://github.com/rayanesebti/slam-study"><u>companion repository</u></a> includes measurements, traces, images and scripts. Install requirements.txt and run python reproduce.py on CPU. Raw inference requires the separate project archive.'],12.95,10.35,space=3)
heading('References')
refs=[
('T. Schöps, T. Sattler and M. Pollefeys. BAD SLAM: Bundle Adjusted Direct RGB-D SLAM. CVPR, 2019. ETH3D SLAM training data.','https://www.eth3d.net/slam_datasets'),
('C. Campos et al. ORB-SLAM3: An Accurate Open-Source Library for Visual, Visual-Inertial, and Multimap SLAM. IEEE Transactions on Robotics 37(6), 2021.','https://arxiv.org/abs/2007.11898'),
('R. Murai, E. Dexheimer and A. J. Davison. MASt3R-SLAM: Real-Time Dense SLAM with 3D Reconstruction Priors. CVPR, 2025.','https://arxiv.org/abs/2412.12392'),
('D. Maggio and L. Carlone. VGGT-SLAM 2.0: Real time Dense Feed-forward Scene Reconstruction. arXiv:2601.19887, 2026.','https://arxiv.org/abs/2601.19887'),
('S. Umeyama. Least-squares estimation of transformation parameters between two point patterns. IEEE TPAMI 13(4), 376–380, 1991.','https://doi.org/10.1109/34.88573'),
('UZ-SLAMLab. ORB_SLAM3, revision 4452a3c. Tracking.cc, lines 2448–2600, and TwoViewReconstruction.cc, lines 476–565. Project measurement snapshot bc091a4.','https://github.com/UZ-SLAMLab/ORB_SLAM3/tree/4452a3c/src')]
for i,(s,url) in enumerate(refs,1):
 a=y;text(L,y+8,'['+str(i)+']',8.9,'B')
 y=para(L+17,y,U-17,s,9.1,10.6,3,0);c.linkURL(url,(L,H-y+2,B,H-a),relative=0,thickness=0)
y+=3;rule(L,y,B,g=.35);y+=5
y=para(L,y,U,'Images © ETH3D contributors [1], CC BY-NC-SA 4.0. Figures 1, 4 and 5 use grayscale reproductions. Figure 4 includes digital attenuation. Image adaptations retain the same license. See github.com/rayanesebti/slam-study for code and data.',8.9,10.5,0)
end()
c.save()
