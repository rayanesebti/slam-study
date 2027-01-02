"""Validate numerical claims against the supplied benchmark observations."""
from analysis import *
import math,re
def check():
 assert stability=={'stable_label_and_timing':168,'stable_label_timing_sensitive':25,'label_sensitive':140}
 assert [list(a[m] for m in models) for a in controls]==[[5,1,'no submap'],[8,1,'no submap'],[16,1,7]]
 assert [round(a['span_m']*100,2) for a in controls]==[0,3.23,51.67]
 assert rotation['inliers'][1]==554 and round(max(rotation['angles_deg']),3)==1.119 and np.linalg.norm(rotation['translation_t21'])>0
 assert [round(a['MASt_fraction'],3) for a in learned]==[.556,.568]
 assert all(a['MASt_calls']==739 for a in learned)
 assert [[round(a[k],1) for k in ['registered_cm','optimized_cm']] for a in learned]==[[13.6,5.2],[13.5,4.7]]
 assert sorted((a['matched_run'],a['recently_lost'],round(a['rmse_cm'],2)) for a in blur)==[(84,0,.18),(163,164,6.78),(163,164,26.5)]
 cam=next(r for r in csvread('accuracy') if r['id']=='1' and r['view']=='global')
 assert int(cam['n'])==11 and round(float(cam['position_m'])*100,2)==1.06 and round(float(cam['rotation_deg']),2)==178.25
 assert all(sum(a['kind']=='baseline' and a['cohort'] not in ['held-out-natural','development','targeted-synthetic'] and a['model']==m for a in runs)==37 for m in models)
 assert all(sum(r['sequence']==s and r['model']==m and r['F03']==1 for r in labels)==5 for s,m in [('camera_shake_3',models[1]),('kidnap_1',models[0])])
 print('Reconciled 120 repeated trials against the per-run observations. Checked supplemental diagnostics and synthetic controls.')
 assert len(natural)==8 and sum(cohorts['diagnostic',m] for m in models)==27
 assert sum(cohorts['baseline',m] for m in models)==247
 assert all(cohorts['diagnostic',m]==9 for m in models)
 assert [cohorts['baseline',m] for m in models]==[83,83,81]
 assert [list(r[m] for m in models) for r in brightness]==[[[0]*5,[14]*5,[37]*5],[[66,67,70,71,76],[14]*5,[38]*5]]
 assert [counts(a+'_brightness_0p4',models[0]) for a in ['planar_2','einstein_global_light_changes_2']]==[[101],[53]]
 assert [(r['frames'],r['attempts'],r['matches'],r['geometry'],r['parallax'],r['accepted']) for r in gates]==[(511,247,234,13,0,0),(740,363,347,13,3,0),(511,261,235,24,1,1)]
 assert gates[1]['over100']==715
 assert [a['matches'] for a in key]==[None,79,None,None,111,101]
 assert [a['ready'] for a in key]==[False,True,False,False,True,True]
 assert winner['inliers'][1]==91 and winner['good']==[0,89,0,9] and winner['checks'][1]['reprojection_first']==2
 assert summary['median_gain']==9 and Counter((r['dark']>=100,r['light']>=100) for r in paired)=={(False,False):121,(True,True):4,(False,True):6}
 assert sorted(round(a['angle'],3) for a in all_attempts if a['decision']=='parallax' and a['level']=='0p8')==[.534,.746,.940]
 assert [risk[k][l] for k in ['exposed','unexposed'] for l in ['windows','failures']]==[86,54,37,25]
 assert len(d)==5 and abs(st.mean(d)-risk['sequence_mean_risk_difference'])<1e-9
 assert len(stages)==15 and max(stages,key=lambda s:s['local'])['id']==218
 assert round(summary['local_median_cm'],1)==7.1
 assert [[round(r[k],1) for k in ('local','registered','optimized')] for r in stages[11:14]]==[[10.6,89.4,43.5],[38.6,74.6,74.6],[5.2,96.6,96.6]]
 assert [round(stages[4][k],3) for k in ('before','after')]==[2.033,.703]
 assert [round(stages[4][k],1) for k in ('registered','optimized')]==[20.4,27.3]
 for m,n in zip(models,[0,4,12]):
  assert len(recovery[m])==5
  assert all(t['phases']['post']['supported_geometry']==n for t in recovery[m])
 for a in recovery[models[0]]:
  e=a['operational_evidence'][-1]
  assert round(a['first_tracking_s'],2)==9.58 and e['label']=='F04' and e['end_censored'] and round(e['start_s'],2)==14.75
 sof=read('ORB_INITIALIZATION_SUMMARY')['sofa_shake']
 assert (sof['match_attempts'],sof['below100'],sof['reconstruction_calls'],sof['accepted_inits'])==(119,118,1,[])
 obs=[r for r in read('targeted_agreement') if 'targeted-checkrt' in r['observer']]
 assert len(obs)==2 and all(r['tracker_state_mismatches']==0 and r['baseline_exports']==r['observer_exports'] for r in obs)
 assert not next(r for r in obs if '0p9' in r['sequence'])['same_export_keys']
 vg=next(r for r in read('gpu_mission_agreement') if r['model']==models[2] and r['sequence']=='ceiling_2')
 assert vg['same_export_keys'] and vg['max_native_center_delta']==vg['max_orientation_delta_deg']==0 and vg['baseline_exports']==229
 assert [int(a) for s,a,b in support]==[1,3,0,1,2,0,0,0] and all(int(b)==0 for s,a,b in support)
 assert len(labels)==len(set(r['id'] for r in labels))==120 and len(patterns)==24
 assert [[total(m,k) for k in ['F01','F02','F03','F04','F06','F13']] for m in models]==[[5,30,19,18,10,23],[0,0,5,10,5,10],['NA']*4+[10,25]]
 assert {r['sequence'] for r in natural if all(p['F13']==5 for p in patterns if p['sequence']==r['sequence'])}=={'ceiling_2','einstein_flashlight'}
 assert [r['F04'] for r in patterns if r['sequence'] in ['camera_shake_3','kidnap_1']]==[5,0,'NA',0,5,'NA']
 assert len(contrasts)==66
 assert [r['eligible'] for r in contrasts if r['axis']=='geometric' and r['condition']=='low_brightness']==[31,15,54]
 assert [[r[m][0] for m in models] for r in perturbations[3:]]==[[0,13,36],[0,15,42],[0,14,31],[101,13,49],[69,13,42]]
 assert next(r for r in diff if r['sequence']==plant)['fail_dark']==4
 print('Checked natural repeat labels, scene contrasts and interventions.')
 print('Checks passed for input support, matched pairs, native decisions, recovery and submap contrasts.')
if __name__=='__main__':check()
