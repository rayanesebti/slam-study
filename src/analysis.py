"""Recompute paper statistics from the supplied observer traces and trial summaries."""
import csv, json, hashlib, statistics as st
from pathlib import Path
from collections import Counter
import numpy as np
from PIL import Image
D=Path('data')
R=Path('results');R.mkdir(exist_ok=True)
def read(name):return json.loads((D/(name+'.json')).read_text(encoding='utf8'))
def csvread(name):
 with (D/(name+'.csv')).open(encoding='utf8') as f:return list(csv.DictReader(f))
def save(name,rows):
 with (R/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
runs=csvread('LAPTOP_RUN_INVENTORY')
assert len(runs)==len(set(a['trial'] for a in runs))==274
models=['ORB-SLAM3','MASt3R-SLAM','VGGT-SLAM']
cohorts=Counter((a['kind'],a['model']) for a in runs)
def counts(seq,model,group=None):
 return sorted(int(a['gt_matched']) for a in runs if a['kind']=='baseline' and a['sequence']==seq and a['model']==model and (group is None or a['cohort']==group))
natural=[]
for s in sorted(set(a['sequence'] for a in runs if a['cohort']=='held-out-natural')):
 x=[counts(s,m,'held-out-natural') for m in models]
 assert all(len(q)==5 for q in x)
 natural.append(dict(sequence=s,frames=next(a['inputs'] for a in runs if a['sequence']==s),**dict(zip(models,x))))
save('natural',natural)
plant='plant_scene_1'
levels=['0p8','0p9']
brightness=[dict(level=l,**{m:counts(plant+'_brightness_'+l,m) for m in models}) for l in levels]
save('brightness',brightness)
assert brightness[0][models[0]]==[0]*5 and brightness[1][models[0]]==[66,67,70,71,76]
traces=read('ORB_INITIALIZATION_CHECKRT')['trials']
gates=[];pairs=[];key=[];all_attempts=[]
for l in levels:
 v=next(v for k,v in traces.items() if '_'+l+'/' in k)
 F=v['frame_evidence']; A={a['timestamp']:a for a in v['attempts']}
 assert len(A)==len(v['attempts'])
 immediate={};hist=[]
 for i,f in enumerate(F):
  a=A.get(f['timestamp'])
  if 508<=i<=510:key.append(dict(level=l,index=i,**f,matches=a['matches'] if a else None))
  if not a:continue
  assert i>0 and f['ready'] and f['features']>100
  if i<511 and not F[i-1]['ready'] and F[i-1]['features']>100:
   immediate[i]=(F[i-1]['timestamp'],f['timestamp'],a['matches'])
  angle=None
  if a['matches']<100:why='matches'
  else:
   assert a['model']=='F'
   g=a['good'];w=max(g);angle=a['angles_deg'][g.index(w)]
   assert g==[c['accepted'] for c in a['checks']]
   for c in a['checks']:
    assert sum(c[k] for k in ['nonfinite','depth_first','depth_second','reprojection_first','reprojection_second','accepted'])==a['inliers'][1]
   need=max(50,int(.9*a['inliers'][1]))
   assert need==a['minimum_good']
   if w<need or sum(h>.7*w for h in g)>1:why='geometry'
   elif angle<=1:why='parallax'
   else:why='accepted'
   assert (why=='accepted')==('accepted_matches' in a)
  hist.append(dict(level=l,index=i,seconds=f['timestamp']-F[0]['timestamp'],matches=a['matches'],decision=why,angle=angle))
 assert len(hist)==len(A)
 all_attempts+=hist;pairs.append(immediate)
 for n in sorted({511,len(F)}):
  z=[x for x in hist if x['index']<n];c=Counter(x['decision'] for x in z)
  gates.append(dict(level=l,frames=n,median_features=st.median(f['features'] for f in F[:n]),median_cells=st.median(f['occupied_cells'] for f in F[:n]),over100=sum(f['features']>100 for f in F[:n]),attempts=len(z),**{a:c[a] for a in ('matches','geometry','parallax','accepted')}))
 if l=='0p9':winner=v['attempts'][-1];assert winner['accepted_matches']==80
save('decisions',all_attempts);save('gates',gates);save('keyframes',key)
x,y=pairs
paired=[]
for i in sorted(x.keys()&y.keys()):
 assert x[i][:2]==y[i][:2]
 paired.append(dict(reference=i-1,candidate=i,dark=x[i][2],light=y[i][2],delta=y[i][2]-x[i][2]))
save('paired',paired)
assert len(paired)==131 and sum(a['delta']>0 for a in paired)==117
risk=read('condition_risk')['operational'][models[0]]['low_brightness']
diff=[]
for s,v in risk['by_sequence'].items():
 a,b=v['exposed'],v['unexposed']
 diff.append(dict(sequence=s,dark=a['windows'],fail_dark=a['failures'],other=b['windows'],fail_other=b['failures'],difference=a['failures']/a['windows']-b['failures']/b['windows']))
save('association',diff)
d=[z['difference'] for z in diff]
ci=np.quantile(np.random.default_rng(20261206).choice(d,(5000,len(d)),replace=True).mean(axis=1),[.025,.975])
assert np.allclose(ci,risk['exploratory_cluster_interval_95'])
recovery=read('RECOVERY_RESULTS')['trials']
assert all(a['phases']['post']['tracker_states']=={'initializing':197} for a in recovery[models[0]])
stages=[]
for v in read('VGGT_STAGES_ceiling_2')['submaps']:
 def score(k):return 100*v['metrics'][k]['per_stage_fit' if k=='local' else 'fixed_final_fit']['translation_m']['rmse']
 stages.append(dict(id=v['submap'],start=v['source_ids'][0],end=v['source_ids'][-1],n=v['matched'],local=score('local'),registered=score('registered'),optimized=score('optimized'),before=v['cost_before'],after=v['cost_after']))
save('submaps_cm',stages)
for r in csvread('frames'):
 assert hashlib.sha256(Path(r['file']).read_bytes()).hexdigest()==r['sha256']
 if r['sequence']==plant:
  for z in key:
   if z['index']==int(r['idx']):assert float(r['timestamp'])==z['timestamp']
summary=dict(cohorts={str(k):v for k,v in cohorts.items()},paired_pass= {str(k):v for k,v in Counter((a['dark']>=100,a['light']>=100) for a in paired).items()},median_gain=st.median(a['delta'] for a in paired),matched_higher=sum(a['delta']>0 for a in paired),risk_difference=st.mean(d),interval=ci.tolist(),winner=winner,local_median_cm=st.median(x['local'] for x in stages),late=[a['matched'] for a in recovery[models[0]]],ceiling_2={g['model']:[t['position_rmse_per_map_m'] for t in g['attempts']] for g in read('repeatability') if g['sequence']=='ceiling_2'})
(R/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':print('Verified',len(runs),'runs,',len(all_attempts),'matching attempts,',len(paired),'common adjacent pairs and',len(stages),'submaps.')
# Additional evidence rows reproduce secondary statements from the supplied summary level.
import re
grid=csvread('grid')
overlap=csvread('overlap')
assert len(overlap)==40 and sum(int(x['common'])>0 for x in overlap)==21 and max(int(x['common']) for x in overlap)==3
assert [sum(int(x['common'])>0 for x in grid if float(x['cap'])==cap and float(x['phase'])==phase) for phase in [0,.05] for cap in [.25,.5,1]]==[0,15,22]*2
support=[(x['seq'],x['common'],next(g['common'] for g in grid if g['sequence']==x['seq'] and g['attempt']=='0' and g['cap']=='0.25' and g['phase']=='0.0')) for x in overlap if x['repeat']=='0']
assert len(support)==8
save('seed_zero_overlap',[dict(sequence=s,exact=int(a),grid=int(b)) for s,a,b in support])
save('late_recovery',[dict(model=m,attempt=a['attempt'],first_tracking_s=a['first_tracking_s'],post_supported=a['phases']['post']['supported_geometry'],post_states=a['phases']['post']['tracker_states'],matched=a['matched']) for m in models for a in recovery[m]])
save('ceiling_rmse',[dict(model=m,attempt=i,map_id=k,rmse_m=val,matched=next(r['gt_matched'] for r in runs if r['model']==m and r['cohort']=='held-out-natural' and r['sequence']=='ceiling_2' and int(r['requested_seed'])==i)) for m,v in summary['ceiling_2'].items() for i,a in enumerate(v) for k,val in a.items()])

# WP2. Count each rule at most once per trial across maps, intervals and fit views.
tags=['F%02d'%i for i in range(1,15)]
labels=[];patterns=[]
for rec in natural:
 s=rec['sequence']
 for m in models:
  g,=[z for z in read('repeatability') if z['model']==m and z['sequence']==s]
  row=[]
  for a in g['attempts']:
   tr,=[t for t in runs if t['model']==m and t['sequence']==s and t['cohort']=='held-out-natural' and int(t['requested_seed'])==a['seed']]
   flags={k:'NA' if k in tags[:4] and a['operational_states'] is None else int(a['labels'].get(k,0)>0) for k in tags}
   row.append(dict(sequence=s,model=m,attempt=a['seed'],id=runs.index(tr),matched=tr['gt_matched'],**flags))
  labels+=row
  patterns.append(dict(sequence=s,model=m,**{k:sum(v[k] for v in row) if row[0][k]!='NA' else 'NA' for k in tags}))
save('run_labels',labels);save('patterns',patterns)
def total(m,k):
 vs=[r[k] for r in patterns if r['model']==m]
 return sum(vs) if 'NA' not in vs else 'NA'
# WP3/4. Difference of overlap proportions, averaging only within-recording contrasts.
contrasts=[];by_scene=[]
for axis,mr in read('condition_risk').items():
 for m,conditions in mr.items():
  for cond,z in conditions.items():
   desc=dict(axis=axis,model=m,condition=cond)
   values=[]
   for s,q in z['by_sequence'].items():
    a,b=q['exposed'],q['unexposed']
    val=a['failures']/a['windows']-b['failures']/b['windows']
    values.append(val)
    by_scene.append(dict(**desc,sequence=s,with_condition=a['windows'],overlap_with=a['failures'],without_condition=b['windows'],overlap_without=b['failures'],difference=val))
   assert len(values)==z['paired_sequences']
   mean=st.mean(values) if values else None
   if values:assert np.isclose(mean,z['sequence_mean_risk_difference'])
   bounds=z['exploratory_cluster_interval_95'] or [None,None]
   if len(values)>=5:
    boot=np.random.default_rng(20261206).choice(values,(5000,len(values)),replace=True).mean(axis=1)
    assert np.allclose(np.quantile(boot,[.025,.975]),bounds)
   contrasts.append(dict(**desc,eligible=z['exposed']['windows']+z['unexposed']['windows'],paired=len(values),difference=mean,lower=bounds[0],upper=bounds[1]))
save('condition_contrasts',contrasts);save('condition_by_scene',by_scene)
perturbations=[]
for s in [plant,plant+'_brightness_0p9',plant+'_brightness_0p8',plant+'_brightness_0p4',plant+'_directional_blur_13',plant+'_temporal_4','planar_2_brightness_0p4','planar_2_temporal_4']:
 perturbations.append(dict(sequence=s,**{m:counts(s,m) for m in models}))
save('interventions',perturbations)

# Independent reconciliation with each saved natural-run summary.
summaries=read('run_summaries')
assert len(summaries)==120
stability=Counter()
for a in summaries:
 rec,=[q for q in labels if (q['sequence'],q['model'],q['attempt'])==(a['sequence'],a['model'],a['seed'])]
 assert int(rec['matched'])==a['coverage']['exported_gt_evaluable_inputs']
 assert {k for k in tags if rec[k]==1}=={k for k,v in a['labels'].items() if v}
 if a['seed']==0:stability.update(a['sensitivity_stability'])
assert len({(a['sequence'],a['model'],a['seed']) for a in summaries})==120
save('sensitivity',[dict(classification=k,records=v) for k,v in sorted(stability.items())])
save('cohort_counts',[dict(cohort=k,**{m:sum(v['cohort']==k and v['model']==m for v in runs) for m in models}) for k in sorted({v['cohort'] for v in runs})])
controls=[]
for keyname,v in read('SYNTHETIC_GT_CHECK').items():
 seq='targeted_planar_'+keyname
 data={t['model']:t['coverage']['exported_gt_evaluable_inputs'] for t in read('SYNTHETIC_RESULTS')['results'] if t['sequence']==seq}
 assert all(counts(seq,m)==([data[m]] if m in data else []) for m in models)
 controls.append(dict(control=keyname,span_m=v['span_m'],median_deg=v['adjacent_parallax_median_deg'],**{m:data.get(m,'no submap') for m in models}))
controls.sort(key=lambda a:a['span_m'])
save('synthetic',controls)
rotation=next(v['full']['accepted'][0] for k,v in read('ORB_SYNTHETIC_CHECKRT')['trials'].items() if 'planar_rotation' in k)
learned=[]
for l in levels:
 a=read('MAST_OBSERVER_plant_scene_1_brightness_'+l)
 last=read('VGGT_STAGES_plant_scene_1_brightness_'+l)['submaps'][-1]
 learned.append(dict(level=l,MASt_calls=a['tracking_calls']['usable'],MASt_fraction=a['native_match_fraction']['median'],VGGT_submap=last['submap'],**{k+'_cm':100*last['metrics'][k]['fixed_final_fit']['translation_m']['rmse'] for k in ['registered','optimized']}))
save('learned_diagnostics',learned)
blur=[]
for r in json.loads(Path('src/evaluator/gpu_mission/CONTROLLED_COMPARISONS.json').read_text(encoding='utf8')):
 if r['sequence'].startswith('planar_2_directional'):
  a=r['models'][models[0]]
  for k,v in a['estimates'].items():blur.append(dict(sequence=r['sequence'],matched_run=a['coverage']['exported_gt_evaluable_inputs'],recently_lost=a['coverage']['tracker_states'].get('recently_lost',0),map=k,rmse_cm=v['global_ape_m']['rmse']*100))
save('planar_blur',blur)
# Check the traced files directly against the original Git blob identifiers.
with open('data/source_map.tsv',encoding='utf8') as f:
 for row in csv.DictReader(f,delimiter='\t'):
  b=Path(row['companion_path']).read_bytes()
  assert hashlib.sha1(('blob %d\0'%len(b)).encode()+b).hexdigest()==row['git_blob'],row

from checks import summarize
summarize(csvread,save,models,labels,contrasts)
