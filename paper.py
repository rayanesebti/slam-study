"""Typeset the report with embedded open fonts and vector data graphics."""
from analysis import *
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from html import escape
W,H=A4;L=49;B=W-L;U=B-L
for n,f in [('S','inter/Inter_400Regular'),('T','inter/Inter_700Bold'),('R','lora/Lora_400Regular'),('Q','lora/Lora_700Bold')]:pm.registerFont(TTFont(n,'fonts/'+f+'.ttf'))
c=Canvas('SLAM_report.pdf',pagesize=A4,invariant=1);c.setTitle('Limits of monocular SLAM: A failure-cause benchmark');c.setAuthor('Rayane Sebti')
ink='#13293F';sea='#006E72';rust='#B74323';gray='#465B69';lin='#C6D5D8';pale='#EDF5F4';white='#FFFFFF'
def txt(x,y,t,z=10,f='S',col=ink,a=0):
 t=str(t);w=pm.stringWidth(t,f,z);x-=w*a
 assert x>=0 and x+w<W+1,(t,x,w)
 c.setFont(f,z);c.setFillColor(HexColor(col));c.drawString(x,H-y,t)
def rect(x,y,w,h,k):
 c.setFillColor(HexColor(k));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def line(x,y,u,v,k=lin,w=.65):
 c.setStrokeColor(HexColor(k));c.setLineWidth(w);c.line(x,H-y,u,H-v)
def dot(x,y,k,r=2):
 c.setFillColor(HexColor(k));c.circle(x,H-y,r,stroke=0,fill=1)
def para(s,x=L,w=U,z=10.7,lead=15.15,f='R',k=ink,after=9):
 global y
 p=Paragraph(escape(s),ParagraphStyle('p',fontName=f,fontSize=z,leading=lead,textColor=HexColor(k),splitLongWords=0))
 _,h=p.wrap(w,900);p.drawOn(c,x,H-y-h);y+=h+after
def cap(t):para(t,z=8.6,lead=11.8,f='S',k=gray,after=13)
def sec(t):
 global y
 txt(L,y+14,t,13.5,'T',sea);y+=22
def page(n,section,title=''):
 global y,num
 num=n;txt(L,32,'VAMR    /    MONOCULAR SLAM',8.3,'T',sea);txt(B,32,section.upper(),8.3,'T',gray,1)
 line(L,42,B,42,ink,1);y=59
 if title:
  c.bookmarkPage('p'+str(n));c.addOutlineEntry(title,'p'+str(n));txt(L,79,title,21.3,'Q');y=94
def end():
 assert y<=792,(num,y)
 print(num,'end',round(y));line(L,798,B,798);txt(L,816,'Rayane Sebti    /    ETH Zürich    •    December 2026',8,'S',gray);txt(B,816,str(num)+'   /   8',8.5,'T',sea,1);c.showPage()
def table(head,rows,ww,sz=9.2,h=20,em=(),left=(0,)):
 global y
 scale=U/sum(ww)
 for j,row in enumerate([head]+rows):
  x=L;rect(L,y,U,h,ink if not j else pale if j in em else '#F5F7F8' if j%2==0 else white)
  for i,(t,d) in enumerate(zip(row,ww)):
   w=d*scale;f='T' if not j or j in em else 'S';z=sz if j else sz-.4
   if pm.stringWidth(str(t),f,z)>w-9:print('wide',num,t,w)
   txt(x+5 if i in left else x+w-5,y+(h+z*.71)/2,t,z,f,white if not j else ink,0 if i in left else 1);x+=w
  y+=h
 line(L,y,B,y);y+=7
def photos(items):
 global y
 w=(U-(len(items)-1)*5)/len(items);h=w*458/739
 for i,(s,j,label,m) in enumerate(items):
  img=Image.open(f'images/{s}_{j}.png').convert('RGB')
  if m!=1:img=Image.fromarray(np.rint(np.array(img)*m).astype('uint8'))
  x=L+i*(w+5);c.drawImage(ImageReader(img),x,H-y-h,w,h);txt(x,y+h+13,label,8.7,'T',gray)
 y+=h+21
def note(title,body):
 global y
 top=y
 txt(L+12,y+12,title,10.3,'T',sea);y+=19;para(body,L+12,U-20,10.1,14.2,'R',ink,4);rect(L,top,2,y-top-4,sea);y+=6
page(1,'Research report')
txt(L,87,'Limits of monocular SLAM:',29,'Q')
txt(L,116,'A failure-cause benchmark',22,'T',sea)
txt(L,144,'Rayane Sebti',10.5,'T');txt(B,144,'Vision Algorithms for Mobile Robotics   /   Semester project',9,'S',gray,1)
y=161
photos([(plant,509,'plant_scene_1   /   frame 509',1),('sofa_shake',250,'sofa_shake   /   frame 250',1),('ceiling_2',1350,'ceiling_2   /   frame 1350',1)])
cap('Figure 1. Original ETH3D monocular images [1]. The same input stream goes to each system. We study how often they return poses, where those poses disagree with ground truth and which scene conditions accompany failure.')

sec('Abstract')
para('Absolute trajectory error describes the poses a system returned. It says little about the intervals when the camera could not be localized. We compare ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM 2.0 on 11 ETH3D recordings and controlled variants. We separate tracking state, pose availability and error, then associate failure intervals with independently measured motion and image conditions.')
para('Across eight recordings with five repeats per system, all three methods showed sustained pose error in every repeat on ceiling_2 and einstein_flashlight. Their responses to loss differed. On kidnap_1, ORB-SLAM3 recovered in five of five runs, while MASt3R-SLAM ended all five without confirmed recovery. VGGT-SLAM lacked a comparable state signal. Sparse common pose times precluded a three-way accuracy ranking.')
sec('1   What fails, when, and under which conditions?')
para('A system can report tracking while its map is inaccurate. Conversely, it can localize a small part of a sequence accurately and miss the rest. We therefore evaluate three questions separately. Can a system start and recover? How accurate are its supported estimates? Which observed conditions distinguish failure intervals from other intervals in the same recording?')
para('We use 247 benchmark runs to study repeated outcomes and input perturbations. A further 27 diagnostic runs expose selected internal decisions. We close with one example in which reducing RGB intensity changed which image pairs ORB-SLAM3 could use to initialize. It illustrates how a candidate explanation can be tested against the implementation.')
note('Scope','The benchmark covers one dataset and three specific implementations. Repeated runs quantify variability on the same inputs. They cannot establish differences between whole families of classical and learned methods.')
end()
page(2,'WP1   /   Protocol','2   Benchmark design and measurements')
para('The camera follows the same recorded motion for all three methods. We preserve RGB order, frame IDs and timestamps. Ground truth (GT) is reserved for evaluation and motion characterization. The systems retain their own keyframe selection and output policies.')
sec('2.1   Systems and experimental units')
para('ORB-SLAM3 [2] uses calibrated monocular input and sparse feature matches. MASt3R-SLAM [3] uses learned correspondences, calibration, 384-pixel processing and a 512-keyframe buffer. VGGT-SLAM 2.0 [4] estimates intrinsics, selects views using a 50-pixel disparity setting and processes up to 16 new views plus one overlapping view per full submap.')
table(['Validated executions','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM','Total'],[['Benchmark',83,83,81,247],['Instrumented',9,9,9,27],['Total',92,92,90,274]],[146,92,106,92,60],em=(3,))
cap('Table 1. One execution is one system run on one input under one configuration. Validation records a completed, usable experiment and permits zero estimated poses. Two additional VGGT synthetic attempts selected just one view and could not form a submap. They are outside the 274.')
para('We developed the evaluation on desk_3, camera_shake_1 and ceiling_1. Eight further natural recordings yielded 8 × 3 × 5 = 120 runs. The remaining 118 benchmark executions covered screening, perturbations, recovery and synthetic controls. The 27 instrumented runs add internal observations. ORB has no controlled seed interface here. Repeats measure execution variability on fixed images and share the same scene.')
sec('2.2   Two independent measurements')
for i,(a,b,d) in enumerate([('RGB + calibration + GT','Characterize input','Timed conditions'),('RGB + model settings','Run and score SLAM','Failure intervals')]):
 for j,s in enumerate([a,b,d]):
  x=L+j*173;rect(x,y,151,29,pale if i==0 else '#F0F2F6');txt(x+75.5,y+18,s,9,'T',sea if not i else ink,.5)
  if j<2:txt(x+162,y+18,'→',12,'T',gray,.5)
 y+=33
cap('Figure 2. The two branches meet on source timestamps. GT enters the lower branch only after inference. Diagnostic logs supply the subsequent mechanism analysis.')
para('The input branch measures 11 conditions. They cover translation and rotation speed, near-pure rotation, texture, brightness, illumination change, dark and bright clipping, directional blur, rotation-compensated parallax and track survival. These are proxies. A dark pixel alone cannot establish an exposure fault.')
para('The output branch records tracker states where available, map identity and final camera poses. We assess geometric error independently of the reported tracking state. Neither the absence of an optional keyframe nor a missing GT sample is sufficient to label tracking loss.')
para('The reference protocol was frozen as v1.0.0 before the eight-sequence batch. The pinned source revisions are 4452a3c (ORB), e6f4e3d (MASt3R) and 35327ac (VGGT). Instrumented executions are compared with the corresponding baseline before their evidence is interpreted.')
end()
page(3,'WP2   /   Trajectory evaluation','3   Availability and geometric accuracy')
para('We match exports to the nearest GT timestamp within 10 ms. For each independent map we fit a proper similarity transform [5] to the matched camera centers. With estimate pᵢ, GT center qᵢ, scale s > 0, rotation R and translation t, we minimize the mean squared residual.')
rect(L,y,U,37,pale);txt(W/2,y+23,'Position RMSE  =  √ [ (1 / N)  Σᵢ  ‖ s R pᵢ + t − qᵢ ‖² ]',12,'T',ink,.5);y+=46
para('N counts matched poses. Each fit needs four or more poses, at least 5 cm GT span and a second-to-first singular value ratio of at least 0.001. We also fit the first 10 s where supported. We report global fits here. Orientation error is the angle of the residual rotation. Relative pose error compares estimated and GT increments over time or distance. Relative comparisons exclude tracking gaps and independent maps.')
sec('3.1   How much of each recording was scored?')
def rng(v):return str(v[0]) if v[0]==v[-1] else f'{v[0]}–{v[-1]}'
table(['ETH3D recording','Inputs','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM'],[[r['sequence'],r['frames']]+[rng(r[m]) for m in models] for r in natural],[175,52,82,99,89],9.0,19,em=(7,8))
cap('Table 2. GT-matched exports, minimum to maximum over five attempts. A single number means identical counts across repeats. Sampling differs across systems. A larger count alone does not imply more accurate tracking.')
para('On sofa_shake all five ORB runs remained in initialization for all 500 frames. The position error is therefore undefined. A result table restricted to finite errors would omit all five failures. The other systems produced some poses, but six or 22 samples offer limited temporal support.')
sec('3.2   Why we do not rank the systems')
para('On ceiling_2, ORB position RMSE varied from 7.4 to 33.3 cm. The run with 7.4 cm had 141 scored poses, the smallest count. MASt3R-SLAM scored 11.2–12.0 cm on 78–82 poses. VGGT-SLAM scored 43.8 cm on 229 poses. The systems sampled different moments. These errors describe each system’s exports.')
para('On the first attempt for each of the eight recordings, exact three-way matches numbered 1, 3, 0, 1, 2, 0, 0 and 0 in Table 2 order. A supplementary 10 Hz grid with interpolation gaps capped at 0.25 s also yielded no three-way ticks in that batch. This leaves too little common support for a paired accuracy ranking.')
cap('The grid samples at 10 Hz from offsets of 0 and 0.05 s. Interpolation stays inside each map and never extrapolates across unsupported boundaries. Exact source-frame matches are the primary comparison.')
end()

page(4,'WP2   /   Failure classification','4   Shared errors and different recoveries')
para('We assign multiple labels per run from 14 rules. Tracker states identify failure to start (F01), a delay of at least 2 s (F02), a recovered loss of at least 0.5 s (F03) or loss without confirmed recovery by the last frame (F04). Recovery requires 0.5 s of tracking. F04 is censored at the end, so later recovery remains possible. VGGT-SLAM supplies no equivalent tracker stream.')
para('For sustained inaccuracy (F13), position error must exceed 20 cm or orientation error 10°. After entry, 70% of the threshold sustains the episode. At least two supported samples must span 0.5 s within one segment. The scale drift proxy (F06) uses 2 s local fits with RMSE ≤5 cm and an absolute log-scale slope above ln(1.2)/2 per second.')
sec('4.1   How often did the same label recur?')
columns=[('F04',0),('F04',1),('F13',0),('F13',1),('F13',2)]
dx=59;startx=B-5*dx
for i,(k,m) in enumerate(columns):
 x=startx+i*dx;col=rust if k=='F04' else sea
 if i in (0,2):
  w=dx*(2 if i==0 else 3)
  rect(x,y,w-2,17,col);txt(x+(w-2)/2,y+11.6,'F04   /   No recovery' if i==0 else 'F13   /   Sustained error',8.3,'T',white,.5)
 txt(x+dx/2-1,y+30,['ORB','MASt3R','VGGT'][m],8.3,'T',ink,.5)
txt(L,y+30,'Runs with evidence out of five',8.8,'T')
y+=36
for r in natural:
 txt(L,y+13,r['sequence'],9.1,'S')
 for i,(k,m) in enumerate(columns):
  val=next(a[k] for a in patterns if a['model']==models[m] and a['sequence']==r['sequence'])
  x=startx+i*dx;col=(['#EFF2F4','#F9DECE','#F9B997','#DA8D68','#BF6241',rust] if k=='F04' else ['#EFF2F4','#D5EAE8','#B3D8D6','#85C1BD','#358C89',sea])[val]
  rect(x,y,dx-2,18,col);txt(x+dx/2-1,y+12.7,val,9,'T',white if val>=4 else ink,.5)
 y+=20
y+=4
cap('Figure 3. Each run contributes at most once per label across maps and alignment views. A zero means no evidence for this rule. Missing poses can prevent evaluation, as on sofa_shake. Shared labels need not occur at the same instant.')
table(['Runs with evidence','F01','F02','F03','F04','F06','F13'],[[m]+[total(m,k) if total(m,k)!='NA' else '—' for k in ['F01','F02','F03','F04','F06','F13']] for m in models],[144]+[59]*6,h=18)
cap('Table 3. Selected labels among 40 runs per system. Dashes denote unavailable signals. These counts depend on output density and can overlap within a run.')
para('Both trackers ended without confirmed recovery on einstein_flashlight in every repeat. On camera_shake_3, MASt3R-SLAM recovered in every repeat while ORB-SLAM3 never confirmed recovery. On kidnap_1 the pattern reversed. Failure to recover therefore depended on the recording.')
para('On ceiling_2, MASt3R-SLAM reported tracking on 1,525 of 1,535 frames in the first run, yet all five runs met F13. A state log alone would miss sustained geometric error.')
para('Rule sensitivity matters. Of 333 evidence records from the first attempts, 168 retained label and timing under the assigned threshold probes, 25 shifted timing and 140 were label-sensitive. These records can overlap and do not count independent physical failures.')
end()
page(5,'WP3–4   /   Conditions and associations','5   Which conditions accompany failure?')
sec('5.1   Measure the input independently')
para('We derive motion from GT and image statistics from the source frames. Fast translation starts at 0.6 m/s and fast rotation at 90°/s. Near-pure rotation combines at most 0.05 m/s with at least 20°/s. We flag low brightness when mean normalized grayscale intensity is at most 0.22. At 640 pixels wide, low texture requires at most 500 Shi–Tomasi corners per megapixel and at most 35% occupancy of a 4 × 6 grid.')
para('A directional blur proxy combines low Laplacian variance (≤0.0003), anisotropic gradients (structure tensor eigenvalue ratio ≤0.55) and at least 500 corners per megapixel. Strongly oriented texture can mimic blur. We also measure clipping, lighting changes, parallax after rotation compensation and track survival. We did not label dynamic objects.')
sec('5.2   Compare intervals within each recording')
para('For the first attempt on each of the eight recordings, we divide source time into nonoverlapping 2 s windows. Each condition needs five measurements and at least 50% support. We mark a window exposed if at least 30% of supported samples meet the rule. For each scene with both exposure states, we subtract the fraction of unexposed windows overlapping an operational failure from the corresponding exposed fraction. Each eligible scene gets equal weight.')
keys=['low_brightness','directional_blur_proxy','low_texture','fast_translation','near_pure_rotation']
names=['Low brightness','Directional blur proxy','Low texture','Fast translation','Near-pure rotation']
def estimate(a):
 if not a['paired']:return '—'
 fmt=lambda v:('%+.1f'%(100*v)).replace('-','−')
 return fmt(a['difference'])+('   ['+fmt(a['lower'])+', '+fmt(a['upper'])+']' if a['lower'] is not None else '')
rows=[]
for k,n in zip(keys,names):
 vals=[a for a in contrasts if a['condition']==k and a['axis']=='operational' and a['model']!=models[2]]
 assert vals[0]['paired']==vals[1]['paired']
 rows.append([n,vals[0]['paired']]+[estimate(a) for a in vals])
table(['Condition','Scenes','ORB-SLAM3','MASt3R-SLAM'],rows,[128,53,154,162],9.4,22,em=(1,2))
cap('Table 4. Differences in failure overlap, in percentage points. Positive values mean more overlap during exposure. Brackets show exploratory 95% percentile intervals from 5,000 scene resamples for five eligible scenes. Dashes indicate no eligible contrast. VGGT-SLAM has no operational labels.')
para('ORB-SLAM3 failures overlapped 54 of 86 dim windows and 25 of 37 other windows. Pooling gives a difference of −4.8 points, compared with −1.8 after pairing by scene. The blur estimates point in the same direction for both trackers, but the intervals include zero. The opposite signs for low texture and fast translation rely on only three scenes each.')
para('On plant_scene_1, four of eleven dim windows and one of two other windows overlapped an ORB failure. On sofa_shake, every eligible window did, regardless of brightness. A zero contrast can thus describe uniform failure as easily as uniform success.')
sec('5.3   Why the association cannot identify a cause')
para('Only 31, 15 and 54 of 132 brightness windows had usable geometric evidence for ORB-SLAM3, MASt3R-SLAM and VGGT-SLAM respectively. Just two, one and three scenes allowed paired contrasts. Loss itself removes poses from this analysis. Moreover, a long failure can overlap conditions that arose after it began. We therefore test selected inputs under controlled changes.')
end()

page(6,'WP4   /   Controlled experiments','6   What changes on the same recording?')
para('We independently scale and round RGB values, apply a horizontal box blur or retain every fourth frame. These changes preserve the scene and the underlying camera path.')
photos([(plant,509,'Original    /    frame 509',1),(plant,509,'RGB × 0.80    /    frame 509',.8),(plant,509,'RGB × 0.90    /    frame 509',.9)])

cap('Figure 4. Original and two digital variants of frame 509 from plant_scene_1 [1]. Attenuation changes contrast and quantization together. It does not reproduce the sensor noise or exposure adjustments of a real camera in dim light.')
titles=['Plant, original','Plant, RGB × 0.90','Plant, RGB × 0.80','Plant, RGB × 0.40','Plant, 13 px blur','Plant, every fourth','Planar, RGB × 0.40','Planar, every fourth']
table(['Input variant','Runs each','ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM'],[[t,len(v[models[0]])]+[rng(v[m]) for m in models] for t,v in zip(titles,perturbations)],[147,63,88,105,94],9.1,18.5,em=(2,3))
cap('Table 5. Range of GT-matched exports. Plant and Planar denote plant_scene_1 and planar_2. The single runs screen for effects. Only selected contrasts were repeated. Counts do not measure geometric accuracy.')
para('All five ORB-SLAM3 runs produced poses at × 0.90 and none did at × 0.80. Both learned systems still exported poses at both levels. Even stronger attenuation on planar_2 left ORB-SLAM3 with 101 poses in one trial. The response depends on the scene.')
sec('6.1   Does tracking return when brightness does?')
para('A second intervention on plant_scene_1 scaled RGB by 0.60 from 14 to 20 s. In all five ORB runs tracking began at 9.58 s. Loss started at 14.75 s and continued to the last image at 27.24 s. The 197 frames after brightness returned were all in initialization.')
for a,b,t,k in [(0,9.5845,'Initializing',gray),(9.5845,14.7454,'Tracking',sea),(14.7454,27.2421,'No confirmed recovery',rust)]:
 x=L+U*a/27.2421;w=U*(b-a)/27.2421;rect(x,y+21,w-1,22,k);txt(x+w/2,y+35,t,8.7,'T',white,.5)
rect(L+U*14/27.2421,y+15,U*6/27.2421,4,rust);txt(L+U*17/27.2421,y+10,'RGB × 0.60',8.3,'T',rust,.5)
for a,t in [(0,'0 s'),(9.5845,'9.58'),(14.7454,'14.75'),(20,'20'),(27.2421,'27.24 s')]:txt(L+U*a/27.2421,y+56,t,8.2,'S',gray,0 if a==0 else 1 if a>27 else .5)
y+=64
cap('Figure 5. ORB state and F04 interval on the source clock. “No confirmed recovery” includes several states. The observation ends with the recording. Recovery beyond that point is unknown.')
para('After restoration, MASt3R-SLAM reported tracking with four supported poses per run. VGGT-SLAM supplied 12. Neither count establishes continuous accuracy.')

end()
page(7,'Case study   /   ORB-SLAM3','7   Inside one initialization failure')
para('Why did ORB-SLAM3 fail to start at × 0.80 on plant_scene_1? We traced one additional execution at each multiplier. In the darker trace, 715 of 740 frames had more than 100 features. Yet 347 of 363 matching attempts fell below 100 correspondences. Of the remaining 16, 13 failed the point-count or ambiguity test and three failed the parallax test. None initialized.')
photos([(plant,i,f'Frame {i}    /    {key[j]["timestamp"]-4519.525822878:.3f} s',1) for j,i in enumerate([508,509,510])])
cap('Figure 6. Original frames [1]. Zero-based indices and elapsed times match both traces.')
table(['Index','RGB × 0.80','RGB × 0.90'],[['508','619 features. Select reference.','740 features. Select reference.'],['509','79 matches. Clear reference.','111 matches. Keep reference at 0.550°.'],['510','645 features. Select new reference.','101 matches. Initialize at 1.156°.']],[47,215,235],9.1,21,left=(0,1,2),em=(2,))
cap('Table 6. Matches and parallax come from the logs. Reference choices are inferred from readiness, feature counts and the pinned control flow [6]. The darker run made no match attempt at frame 510.')

para('At frame 509 the darker run cleared its reference. The brighter run retained frame 508 despite insufficient parallax. At frame 510 it found 91 fundamental-matrix inliers. Its four pose candidates retained 0, 89, 0 and 9 points. The best cleared the minimum of max(50, floor(0.9 × 91)) = 81. Only one candidate exceeded 70% of the best count, and its parallax exceeded 1° [6].')
sec('7.1   Does the difference persist on comparable pairs?')
start=y;xx=L+30;yy=y+140;mx=max(max(v['dark'],v['light']) for v in paired);lim=160 if mx<160 else 200
def X(a):return xx+174*a/lim
def Y(a):return yy-119*a/lim
for u in range(0,lim+1,50):
 line(X(u),yy,X(u),Y(lim),lin,.45);line(xx,Y(u),X(lim),Y(u),lin,.45)
 txt(X(u),yy+12,u,7.7,'S',gray,.5);txt(xx-6,Y(u)+2,u,7.7,'S',gray,1)
txt(xx,start+10,'Matches at × 0.90',8.6,'T');txt(X(lim/2),yy+26,'Matches at × 0.80',8.6,'T',ink,.5)
line(xx,yy,X(lim),Y(lim),gray,.9)
for a in paired:dot(X(a['dark']),Y(a['light']),rust if a['dark']<100<=a['light'] else sea,1.9)
y+=1
para('We paired simultaneous attempts when both preceding frames had over 100 features and readiness was false, suggesting a common adjacent reference.',L+226,U-226,10.15,14)
para('Of 131 pairs, 117 gave more matches at 0.90. The median gain was nine. Six pairs reached 100 only at 0.90, four passed at both levels and 121 passed at neither.',L+226,U-226,10.15,14)
y=max(y,start+176)
cap('Figure 7. Each dot is a pair. Orange marks passes only at × 0.90. The diagonal marks equality. Brightness affects reference selection, so the selected pairs cannot identify an unconditional effect.')
para('Diagnostic and baseline states and export counts agreed. At × 0.90 the exported IDs differed, so the three-frame path is specific to the diagnostic trace.')
end()

page(8,'WP4   /   Discussion and references','8   Conclusions and open problems')
para('All three systems exhibited sustained pose error on two recordings. Recovery depended on the tracker and the scene. The sharp response to darkening on plant_scene_1 did not transfer directly to planar_2.')
sec('8.1   Research priorities')
para('We prioritize problems that most limit interpretation across systems.')
note('1   Detect inaccurate tracking while it happens','On ceiling_2, state and final accuracy disagreed. Record first-available and revised poses with comparable timestamps for all systems. Test whether an online confidence signal can warn of error before the next map update.')
note('2   Measure recovery on a common clock','Opposite recovery outcomes on two recordings call for a common test. Require both sustained pose delivery and a return to an error tolerance. Record rejected views and submap delays so sparse selection can be distinguished from loss.')
note('3   Test which changes improve initialization','For plant_scene_1, repeat matching with fixed reference IDs and vary the correspondence threshold. Measure valid starts and downstream error together. Passing more pairs into reconstruction may also admit poor geometry.')
sec('8.2   Limits and reproducibility')
para('One dataset, selective pose support and exploratory case selection limit generalization. Thresholds remain provisional pending independent blinded review. Repeats share the same images. The ORB trace explains decisions in a recorded execution but cannot identify the cause of each mismatch.')
para('At github.com/rayanesebti/slam-study, install requirements.txt and run python reproduce.py. This CPU build uses the included measurements, traces and images. Full inference requires the original systems and data.',z=10.0,lead=13.7)
c.linkURL('https://github.com/rayanesebti/slam-study',(L,H-y+7,B,H-y+51),relative=0,thickness=0)
sec('References')
refs=[
('T. Schöps, T. Sattler and M. Pollefeys. BAD SLAM: Bundle Adjusted Direct RGB-D SLAM. CVPR, 2019. ETH3D SLAM training data.','https://www.eth3d.net/slam_datasets'),
('C. Campos et al. ORB-SLAM3: An Accurate Open-Source Library for Visual, Visual-Inertial, and Multimap SLAM. IEEE Transactions on Robotics 37(6), 2021.','https://arxiv.org/abs/2007.11898'),
('R. Murai, E. Dexheimer and A. J. Davison. MASt3R-SLAM: Real-Time Dense SLAM with 3D Reconstruction Priors. CVPR, 2025.','https://arxiv.org/abs/2412.12392'),
('D. Maggio and L. Carlone. VGGT-SLAM 2.0: Real time Dense Feed-forward Scene Reconstruction. arXiv:2601.19887, 2026.','https://arxiv.org/abs/2601.19887'),
('S. Umeyama. Least-squares estimation of transformation parameters between two point patterns. IEEE TPAMI 13(4), 376–380, 1991.','https://doi.org/10.1109/34.88573'),
('UZ-SLAMLab. ORB_SLAM3, revision 4452a3c. Tracking.cc, lines 2448–2600, and TwoViewReconstruction.cc, lines 476–565. Project measurement snapshot bc091a4.','https://github.com/UZ-SLAMLab/ORB_SLAM3/tree/4452a3c/src')]
for i,(s,url) in enumerate(refs,1):
 a=y;txt(L,y+8,'['+str(i)+']',8.6,'T',sea);para(s,L+21,U-21,8.65,11.3,'S',ink,4);c.linkURL(url,(L,H-y+2,B,H-a),relative=0,thickness=0)
y+=5
cap('Images © ETH3D contributors [1], CC BY-NC-SA 4.0. Figure 4 adapts pixel intensities under the same license. Original frames were retrieved by source index. Numerical results are from the recorded benchmark.')
end()
c.save()
