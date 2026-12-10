import json, sys, re, math
sys.path.insert(0,'portal'); import core
import numpy as np, pandas as pd
import opsmodel as M, stats as ST
import mock_company as MC
R='results/'
out={}
# ---- benchmark
bench={}
for s in ['dev','hard_dev','sealed','hard_sealed']:
    d=json.load(open(R+f'benchmark_{s}.json'))
    sc={}
    for b,v in d['scores'].items():
        sc[b]={'card':v['card'],'diag':{k:v.get('diagnostics',{}).get(k) for k in ['exact_best','close_calls','heuristic_near_best','evaluated','p3_stations','p3b_median_abs_err','best_plan_mix']}}
    rows=[]
    for r in d['rows']:
        pt=r['plans_true']; pm=r['plans_model']
        rows.append(dict(band=r['band'],idx=r['idx'],workers=r['workers'],stations=r['stations'],lam=round(r['lam'],2),
          tt=r['true_total_h']*60,pt_=r['pred_total_h']*60,
          tw=[x*60 for x in r['true_waits_h']],pw=[x*60 for x in r['pred_waits_h']],
          pick=r['pick'],best=r['best_true'],bv=round(r['best_true_value']),pv=round(r['pick_true_value']),
          prom=round(r['pick_promised_gross']) if r['pick_promised_gross'] is not None else None,
          deliv=round(r['pick_true_gross']) if r['pick_true_gross'] is not None else None,
          plans=[[k,round(v),round(pm.get(k,float('nan'))) if pm.get(k) is not None else None] for k,v in sorted(pt.items(),key=lambda x:-x[1])]))
    bench[s]={'generated':d['generated_utc'],'rev':d['code_revision'],'scores':sc,'rows':rows}
out['bench']=bench
# ---- coverage
cov={}
for f,k in [('coverage.json','r1'),('coverage2.json','r2')]:
    d=json.load(open(R+f)); pts=[]
    for r in d['rows']:
        for i,s in enumerate(r['stations']):
            if s['true']>0 and s['point']>0:
                pts.append([round(s['rho'],3),round(s['lo']/s['true'],4),round(s['point']/s['true'],4),round(s['hi']/s['true'],4),int(s['covered']),i])
    cov[k]={'pooled':d['pooled'],'by_band':d['by_band'],'verdict':d['verdict'],'pts':pts}
out['coverage']=cov
a=json.load(open(R+'approx_error.json'))
out['approx']={'first':a['first'],'down':a['downstream'],'companies':a['companies'],'st':[[s['pos'],round(s['rho'],3),round(s['cv'],3),round(s['lr'],4)] for s in a['stations']]}
q=json.load(open(R+'qna_heldout.json')); out['qna']=q
out['real2']=json.load(open(R+'real2.json'))
# ---- bank tables from md
md=open('docs/REAL_DATA_VALIDATION.md').read()
def mdtable(sec):
    lines=[l for l in sec.splitlines() if l.startswith('|')]
    rows=[[c.strip() for c in l.strip('|').split('|')] for l in lines]
    return [rows[0]]+[r for r in rows[2:]]
parts=md.split('### ')
out['bank']={'phase1':mdtable(md.split('## Phase 1')[1].split('Frozen at')[0]),
 'holdout':mdtable(md.split('## Phase 2')[1].split('Reported, not gated')[0]),
 'forecast':mdtable(md.split('### Forecast version')[1].split('TOST (reported)')[0]),
 'byhour':mdtable(md.split('### By hour of day')[1].split('###')[0]),
 'byload':mdtable(md.split('### By load')[1].split('###')[0])}
# ---- verification tables
v=open('docs/VERIFICATION_REPORT.md').read()
ver={}
for sec in v.split('### ')[1:]:
    title=sec.splitlines()[0].strip()
    t=mdtable(sec.split('**Layer 3b')[0])
    ver[title]=t
    if '**Layer 3b' in sec: ver['Layer 3b: approximations and findings']=mdtable(sec.split('**Layer 3b')[1])
out['verification']={'header':v.splitlines()[2],'tables':ver}
# ---- changelog
cl=open('docs/CHANGELOG.md').read()
entries=[]
for e in cl.split('\n## ')[1:]:
    head,body=e.split('\n',1)
    m=re.match(r'(C-\d{3})\s*(?:\u2014|:|-)\s*(.*)',head.strip())
    entries.append({'id':m.group(1),'title':m.group(2).strip(),'body':body.strip().rstrip('-').strip()})
out['changelog']=entries
# ---- Tyler's grill
arr=pd.read_csv('data/public/tylers_grill_arrivals.csv').iloc[:,0].to_numpy()
svc=pd.read_csv('data/public/tylers_grill_service.csv').iloc[:,0].to_numpy()
out['tyler']={'arr':[round(float(x),1) for x in arr],'svc':[round(float(x),1) for x in svc]}
ks=ST.ks_exponential(svc/3600.0,n_boot=499,seed=1)
out['tyler']['ks']={'D':ks.statistic,'p':ks.p_value,'cv':float(svc.std(ddof=1)/svc.mean()),'mean':float(svc.mean())}
# whole-day chi2 at 5 min
clock=pd.Timestamp('2005-01-01 07:30')+pd.to_timedelta(arr,unit='s')
def chi(lo,hi,b):
    lo=pd.Timestamp(f'2005-01-01 {lo}');hi=pd.Timestamp(f'2005-01-01 {hi}')
    sel=clock[(clock>=lo)&(clock<hi)]
    c=(pd.Series(1,index=sel).resample(f'{b}min').sum().reindex(pd.date_range(lo,hi,freq=f'{b}min',inclusive='left'),fill_value=0))
    r=ST.chi2_poisson(c.to_numpy()); return {'stat':r.statistic,'df':r.df,'p':r.p_value,'n':len(c),'mean':float(c.mean())}
out['tyler']['chi']={'day5':chi('07:30','20:30',5),'h11_2':chi('11:00','12:00',2),'h15_2':chi('15:00','16:00',2),'h9_2':chi('09:00','10:00',2)}
# ---- warehouse waves: orders per 15 min over a sample week + per-minute histogram of batch sizes
o=pd.read_csv('data/public/warehouse_orders.csv',parse_dates=['created_at'])
bm=o.groupby('created_at').size()
out['wave']={'orders':len(o),'distinct_minutes':int(bm.size),'max_batch':int(bm.max()),
  'batch_sizes':[int(x) for x in np.percentile(bm,[50,75,90,99])]}
wk=o[(o.created_at>='2023-02-06')&(o.created_at<'2023-02-11')]
s=wk.set_index('created_at').resample('15min').size()
s=s[(s.index.hour>=7)&(s.index.hour<19)]
out['wave']['week']=[[t.strftime('%a %H:%M'),int(c)] for t,c in s.items()]
# ---- warehouse demand: skewness distribution
w=pd.read_csv('data/public/warehouse_weekly_demand.csv')
sk=w.groupby('reference')['units'].agg(['mean','std','count']).reset_index()
out['demand']={'products':int(sk.shape[0]),'rows':len(w)}
# ---- factory table already in real2
# ---- mock company
hist=MC.history(20000,7); g=MC.gate(hist); est=MC.estimates(hist)
workers={s.name:s.workers for s in MC.TRUTH}
op=MC.operation_from(est,workers); mvh=MC.model_vs_history(op,hist)
plan=MC.rank(op,MC.CANDIDATES,budget=80000)
out['mock']={'truth':[s.__dict__ for s in MC.TRUTH],'lam':MC.TRUTH_LAMBDA,'costs':MC.COSTS,
  'cands':[c.__dict__ for c in MC.CANDIDATES],'est':est.to_dict(orient='records'),'mvh':mvh.to_dict(orient='records'),
  'gate':str(g)[:600]}
print(type(plan)); 
try:
  out['mock']['plan']=json.loads(json.dumps(plan.__dict__ if hasattr(plan,'__dict__') else plan, default=lambda x: x.__dict__ if hasattr(x,'__dict__') else str(x)))
except Exception as ex: print('plan',ex); out['mock']['plan']=str(plan)[:3000]
def _nonan(x):
    if isinstance(x,float) and (x!=x or x in (float('inf'),float('-inf'))): return None
    if isinstance(x,dict): return {k:_nonan(v) for k,v in x.items()}
    if isinstance(x,list): return [_nonan(v) for v in x]
    return x
_txt=json.dumps(_nonan(json.loads(json.dumps(out,default=float))),separators=(',',':'),allow_nan=False)
open('site/data.json','w').write(_txt)  # serialize fully before touching the file
import os;print(os.path.getsize('site/data.json'))
