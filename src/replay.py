"""Replay the fixed final-trajectory protocol on compact numerical observations."""
from pathlib import Path
import sys, json, gzip, csv
from collections import defaultdict
import numpy as np
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'src/evaluator'))
from metrics import evaluate
from events import operational, geometric
from evaluate import annotate

def rows(name):
    with (root / 'data' / (name + '.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def check():
    config=json.loads((root/'src/evaluator/provisional.json').read_text())
    with gzip.open(root/'data/observations.json.gz','rt') as f:
        saved=json.load(f)
    by_id=defaultdict(list)
    for e in rows('flags'):
        by_id[int(e['id'])].append(e)
    expected={(int(r['id']),r['map'],r['view']):r for r in rows('accuracy')}
    n=0
    frame_sets=defaultdict(list)
    totals=rows('trials')
    assert len(totals)==len(saved['trials'])==274
    for i,(obs,r) in enumerate(zip(saved['trials'],totals)):
        name=obs['sequence']
        assert int(r['id'])==i==obs['id'] and name==r['sequence']
        clock=np.asarray(saved['clock'][name])
        stamps=clock[:,0]
        valid=np.abs(stamps-clock[:,1])<=config['gt_tolerance_s']
        seq=dict(stamps=stamps,times=stamps-stamps[0],gt=clock[:,1:],valid=valid)
        states=np.array([x or 'unknown' for x in obs['states']])
        assert len(states)==len(stamps)==int(r['inputs'])
        events=operational(seq['times'],states,config)
        continuity=np.ones(len(states),bool) if r['model']=='VGGT-SLAM' else None
        matched=set()
        for m,values in obs['maps'].items():
            array=np.array(values).reshape(-1,8)
            ids=array[:,0].astype(int)
            matched.update(ids[valid[ids]])
            poses=np.column_stack((stamps[ids],array[:,1:]))
            for view in ('global','reference'):
                result,points,pairs,windows=evaluate(seq,ids,poses,states,config,view,continuity)
                if i==1 and view=='global':
                    angles=[p['rotation_rpe_deg'] for p in pairs if p['family']=='consecutive']
                    assert len(angles)==9 and round(np.sqrt(np.mean(np.square(angles))),2)==1.33
                ref=expected.pop((i,m,view))
                assert result['matched_poses']==int(ref['n'])
                for key,col in [('position_ape_m','position_m'),('orientation_ape_deg','rotation_deg')]:
                    v=result.get(key,{}).get('rmse')
                    if ref[col]:
                        assert np.isclose(v,float(ref[col]),atol=1e-7,rtol=1e-8),(i,m,view,v)
                        n+=1
                    else:
                        assert v is None
                events.extend(dict(e,map_id=m,alignment=view) for e in geometric(points,pairs,windows,config))
        assert len(matched)==int(r['gt_matched'])
        if r['cohort']=='held-out-natural':
            frame_sets[name,r['requested_seed']].append(matched)
        actual=list(annotate(events,seq,str(i),r['profile']))
        def key(e):
            return (e['label'],e.get('alignment') or e.get('view') or '',e.get('map_id') or e.get('map') or '',
                    float(e['start_s']),float(e['end_s']),float(e['recovery_s']) if e.get('recovery_s') else -1)
        assert sorted(map(key,actual))==sorted(map(key,by_id[i])),i
    for row in rows('overlap'):
        group=frame_sets[row['seq'],row['repeat']]
        assert len(group)==3 and len(set.intersection(*group))==int(row['common'])
    assert not expected and n==930
    print('Replayed 274 runs, 930 defined map errors, 1,767 timed labels and 40 exact-frame comparisons.')
if __name__=='__main__':
    check()
