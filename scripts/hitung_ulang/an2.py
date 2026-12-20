from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,str(BASE/'scripts'))
import numpy as np, pandas as pd
from scipy import stats
import evaluasi_signifikansi as es
P=pd.read_pickle(str(OUT/'wf_pred.pkl')); L1=pd.read_pickle(str(OUT/'wf_pred_l1.pkl')); L2=pd.read_pickle(str(OUT/'wf_pred_l2.pkl'))
key=['pasar','komoditas','tanggal','h','fold']
M=P.merge(L1[key+['pred']].rename(columns={'pred':'p_l1'}),on=key,how='left').merge(L2[key+['pred','lam','gate','aktif']].rename(columns={'pred':'p_l2'}),on=key,how='left')
print('baris tanpa l1/l2:',M.p_l1.isna().sum(),M.p_l2.isna().sum(), len(M))
for c,n in (('pred','lgbm'),('p_l1','l1fitur'),('p_l2','l2gate')): M['ae_'+n]=(M.harga_target-M[c]).abs()
M['ae_b']=(M.harga_target-M.harga).abs()
rows=[]
for (h,f),g in M.groupby(['h','fold']):
    rows.append(dict(h=h,fold=f,n=len(g),lam=g.lam.iloc[0],gate=g.gate.iloc[0],aktif=g.aktif.iloc[0],mae_b=g.ae_b.mean(),**{k:g['ae_'+k].mean() for k in ('lgbm','l1fitur','l2gate')}))
T=pd.DataFrame(rows)
for k in ('lgbm','l1fitur','l2gate'): T['sel_'+k]=(T[k]/T.mae_b-1)*100
print(T.round(2).to_string())
pool=[]
for h,g in M.groupby('h'):
    r=dict(h=h,n=len(g),mae_b=g.ae_b.mean())
    for k in ('lgbm','l1fitur','l2gate'):
        d=(g.ae_b-g['ae_'+k]).groupby(g.tanggal_target).mean()
        r[k]=g['ae_'+k].mean(); r['rasio_'+k]=g['ae_'+k].mean()/g.ae_b.mean()
        x=es.dm_test(d.to_numpy(),h); r['dm_'+k]=x['stat']; r['p_'+k]=2*stats.t.sf(abs(x['stat']),x['T']-1)
    pool.append(r)
Pl=pd.DataFrame(pool); print(Pl.round(4).T.to_string())
# series wins for l2
for k in ('lgbm','l1fitur','l2gate'):
    s=M.groupby(['h','komoditas','pasar']).apply(lambda g:(g['ae_'+k].mean()<g.ae_b.mean()))
    print(k,'deret menang',s.groupby('h').sum().to_dict())
pd.to_pickle(dict(T=T,Pl=Pl,M=M),str(OUT/'R_var.pkl'))
