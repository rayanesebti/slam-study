"""Recompute overlap, duration, sensitivity and recovery from the individual trials."""
from itertools import product
from collections import defaultdict
from statistics import mean
import math

def summarize(read,save,models,labels,contrasts):
    trials=read('trials')
    assert len(trials)==274
    natural=[r for r in trials if r['cohort']=='held-out-natural']
    by_id={r['id']:r for r in trials}
    flags=defaultdict(list)
    for e in read('flags'):
        flags[e['id']].append(e)
    assert sum(len(v) for v in flags.values())==1767
    assert all(len(flags[r['id']])==int(r['n']) for r in trials)
    at={(r['sequence'],r['model'],int(r['requested_seed'])):r for r in natural}
    for r in labels:
        t=at[r['sequence'],r['model'],r['attempt']]
        assert {e['label'] for e in flags[t['id']]}=={k for k in r if k.startswith('F') and r[k]==1}
    paired=[]
    pairs=[]
    for s in sorted({t['sequence'] for t in natural}):
        for attempt in range(5):
            group=[at[s,m,attempt] for m in models]
            for view in ['either','global','reference']:
                spans=[[e for e in flags[t['id']] if e['label']=='F13' and view in ('either',e['view'])] for t in group]
                overlaps=any(max(float(e['start_s']) for e in a)<min(float(e['end_s']) for e in a) for a in product(*spans))
                paired.append(dict(sequence=s,attempt=attempt,fit=view,all_flagged=int(all(spans)),three_way_time_overlap=int(overlaps)))
                for i,j in ((0,1),(0,2),(1,2)):
                    overlap=any(max(float(a['start_s']),float(b['start_s'])) < min(float(a['end_s']),float(b['end_s'])) for a,b in product(spans[i],spans[j]))
                    pairs.append(dict(sequence=s,attempt=attempt,fit=view,first=models[i],second=models[j],
                                      both_flagged=int(bool(spans[i] and spans[j])),time_overlap=int(overlap)))
    save('pairwise_timing',pairs)
    for scene in ('ceiling_2','einstein_flashlight'):
        learned=[p for p in pairs if p['sequence']==scene and p['first']==models[1] and p['fit']=='global']
        assert len(learned)==5 and all(p['time_overlap'] for p in learned)
    save('timing',paired)
    assert sum(q['all_flagged'] for q in paired if q['fit']=='either')==10
    assert not any(q['three_way_time_overlap'] for q in paired)
    lost=[]
    for r in natural:
        for e in flags[r['id']]:
            if e['label']=='F04':
                lost.append(dict(sequence=r['sequence'],model=r['model'],attempt=r['requested_seed'],seconds_to_end=float(e['duration'])))
    save('loss_to_end',lost)
    assert sum(r['model']==models[0] and r['seconds_to_end']<.5 for r in lost)==7
    late=[]
    for t in trials:
        if t['kind']=='baseline' and t['model']==models[0] and t['sequence'] in ('plant_scene_1','plant_scene_1_brightness_window_late_0p6'):
            es=[e for e in flags[t['id']] if e['label'] in ('F03','F04') and 14<=float(e['start_s'])<20]
            assert len(es)<=1
            late.append(dict(input=t['sequence'],id=t['id'],matched=t['gt_matched'],loss_s=es[0]['start_s'] if es else '',recovered_s=es[0]['recovery_s'] if es else ''))
    assert len(late)==10 and sum(bool(r['loss_s']) for r in late)==9
    assert sum(bool(r['recovered_s']) for r in late)==4
    assert round(max(float(r['recovered_s'] or 0) for r in late),2)==17.25
    save('recovery_comparison',sorted(late,key=lambda r:(r['input'],int(r['id']))))
    variants=read('sensitivity')
    assert len(variants)==3840
    study=[]
    for variant in ['reference_rules']+sorted({x['variant'] for x in variants}):
        v=natural if variant=='reference_rules' else [x for x in variants if x['variant']==variant]
        for m in models:
            selected=[r for r in v if by_id[r['id']]['model']==m]
            assert len(selected)==40
            study.append(dict(variant=variant,model=m,**{'F%02d'%i:sum(('F%02d'%i) in r['labels'].split() for r in selected) for i in range(1,15) if m!=models[2] or i>=5}))
    save('sensitivity_counts',study)
    assert [r['F13'] for r in study if r['variant']=='F13_stricter']==[21,10,25]
    assert [r['F13'] for r in study if r['variant']=='gap_025']==[23,9,20]
    wins=[r for r in read('windows') if by_id[r['id']]['requested_seed']=='0']
    states_by_time=defaultdict(dict)
    support=defaultdict(list)
    for w in read('windows'):
        t=by_id[w['id']]
        states_by_time[t['sequence'],t['requested_seed'],float(w['t'])][t['model']]=w['geometric']
        support[t['sequence'],t['requested_seed'],w['t']].append(w['geometric']!='unsupported')
    joint=defaultdict(int)
    for (seq,attempt,start),states in support.items():
        assert len(states)==3
        joint[seq]+=int(all(states))
    assert joint['ceiling_2']==20 and joint['einstein_flashlight']==0
    save('joint_windows',[dict(sequence=k,comparable_windows=v) for k,v in joint.items()])
    common=[dict(sequence=scene,attempt=attempt,start_s=start,end_s=start+2,**{m:values[m] for m in models})
            for (scene,attempt,start),values in sorted(states_by_time.items())
            if all(values[m] in ('failure','non_failure') for m in models)]
    assert len(common)==20 and {r['start_s'] for r in common}=={8,14,16,20}
    assert all(r['sequence']=='ceiling_2' for r in common)
    for r in common:
        if r['start_s']==8:
            assert all(r[m]=='failure' for m in models)
            for m,code in zip(models[1:],['F13','F06']):
                run=at[r['sequence'],m,int(r['attempt'])]
                assert any(f['label']==code and float(f['start_s'])<10 and float(f['end_s'])>8 for f in flags[run['id']])
    assert [sum(r[m]=='failure' for r in common if r['start_s']!=8) for m in models]==[14,0,15]
    save('paired_windows',common)
    assert len(wins)==396 and sum(w['full']=='True' for w in wins)==372
    for rec in contrasts:
        axis=rec['axis'];c=rec['condition'];eligible=0
        grouped=defaultdict(lambda: [[],[]])
        for w in wins:
            t=by_id[w['id']]
            if t['model']==rec['model'] and w[axis] in ['failure','non_failure'] and w[c]:
                grouped[t['sequence']][int(w[c])].append(w[axis]=='failure')
                eligible+=1
        diff=[mean(yes)-mean(no) for no,yes in grouped.values() if no and yes]
        assert eligible==rec['eligible'] and len(diff)==rec['paired'],(rec,eligible,diff)
        if diff:assert math.isclose(mean(diff),rec['difference'],abs_tol=1e-10)
    print('Checked event intersections, censoring, all 32 alternatives and 66 condition comparisons.')
