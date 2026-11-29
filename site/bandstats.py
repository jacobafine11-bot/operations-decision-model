import json, numpy as np
from scipy import stats as sp
R='results/'
rows=[]
for s in ['sealed','hard_sealed']:
    for r in json.load(open(R+f'benchmark_{s}.json'))['rows']: r['set']=s; rows.append(r)
RULE='Process change at bottleneck'
def near(v,best): return v >= best - max(0.1*abs(best),2000)
out={}
for band in ['S','L','all']:
    rs=[r for r in rows if band=='all' or r['band']==band]
    lr=np.array([np.log(r['pred_total_h']/r['true_total_h']) for r in rs])
    n=len(lr); m=lr.mean(); se=lr.std(ddof=1)/np.sqrt(n); mg=np.log(1.05)
    p1=sp.t.sf((m+mg)/se,n-1); p2=sp.t.cdf((m-mg)/se,n-1)
    abserr=np.abs(np.exp(lr)-1)
    # station waits >=1 min
    sw=[abs(p/t-1) for r in rs for p,t in zip(r['pred_waits_h'],r['true_waits_h']) if t*60>=1]
    exact=sum(r['pick']==r['best_true'] for r in rs)
    mnear=sum(near(r['pick_true_value'],r['best_true_value']) for r in rs)
    rv=[r['plans_true'].get(RULE,0.0) for r in rs]
    hnear=sum(near(v,r['best_true_value']) for v,r in zip(rv,rs))
    # McNemar exact: discordant pairs
    b=sum(near(r['pick_true_value'],r['best_true_value']) and not near(v,r['best_true_value']) for v,r in zip(rv,rs))
    c=sum((not near(r['pick_true_value'],r['best_true_value'])) and near(v,r['best_true_value']) for v,r in zip(rv,rs))
    pmc=sp.binomtest(b,b+c,0.5).pvalue if b+c>0 else 1.0
    cap_m=np.array([r['pick_true_value']/r['best_true_value'] if r['best_true_value']>0 else 1 for r in rs])
    cap_h=np.array([v/r['best_true_value'] if r['best_true_value']>0 else 1 for v,r in zip(rv,rs)])
    left_m=np.array([r['best_true_value']-r['pick_true_value'] for r in rs]); left_h=np.array([r['best_true_value']-v for v,r in zip(rv,rs)])
    w=sp.wilcoxon(left_h,left_m,alternative='greater') if np.any(left_h-left_m!=0) else None
    ci=sp.binomtest(exact,n).proportion_ci(0.95,'exact')
    promise=[abs(r['pick_promised_gross']/r['pick_true_gross']-1) for r in rs if r['pick']!='Do nothing' and r['pick_true_gross']]
    out[band]=dict(n=n,tt_med_abs=float(np.median(abserr)),tt_mean_ratio=float(np.exp(m)),tt_tost_p=float(max(p1,p2)),tt_within5=int((abserr<=0.05).sum()),
      sw_n=len(sw),sw_med=float(np.median(sw)),exact=exact,exact_ci=[ci.low,ci.high],model_near=mnear,rule_near=hnear,mcnemar_b=b,mcnemar_c=c,mcnemar_p=pmc,
      cap_model_mean=float(cap_m.mean()),cap_rule_mean=float(cap_h.mean()),cap_rule_median=float(np.median(cap_h)),
      left_model_total=float(left_m.sum()),left_rule_total=float(left_h.sum()),left_model_mean=float(left_m.mean()),left_rule_mean=float(left_h.mean()),
      wilcoxon_p=float(w.pvalue) if w else None, rule_loses=int(sum(v<-2000 for v in rv)), promise_med=float(np.median(promise)), promise_n=len(promise),
      tt_abs=[float(x) for x in abserr], sw_abs=[float(x) for x in sw])
S,L=out['S'],out['L']
mw_tt=sp.mannwhitneyu(S['tt_abs'],L['tt_abs']); mw_sw=sp.mannwhitneyu(S['sw_abs'],L['sw_abs'])
fe=sp.fisher_exact([[S['exact'],S['n']-S['exact']],[L['exact'],L['n']-L['exact']]])
out['compare']=dict(tt_mw_p=float(mw_tt.pvalue),sw_mw_p=float(mw_sw.pvalue),exact_fisher_p=float(fe.pvalue))
for b in ['S','L','all']:
    o=out[b]; print(b,{k:(round(v,4) if isinstance(v,float) else v) for k,v in o.items() if k not in('tt_abs','sw_abs')})
print(out['compare'])
for b in out:
    if b!='compare': out[b].pop('tt_abs'); out[b].pop('sw_abs')
json.dump(out,open('/home/claude/site/bandstats.json','w'))
