from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,str(BASE/'scripts'))
import pandas as pd, numpy as np
from scipy import stats
import evaluasi_signifikansi as es
piv=pd.read_csv(str(Path(__file__).parent/'piv.csv'),index_col=0,parse_dates=True)
P=pd.read_pickle(str(OUT/'wf_pred.pkl')); P['uid']=P.komoditas+'|'+P.pasar
A=piv.to_numpy(); idx=piv.index; cols=piv.columns
res=[]; rows={}; origins_all=None
for name in ('ETS','ARIMA'):
    f=pd.read_csv(f'{OUT}/sf13_{name}.csv',parse_dates=['origin'])
    n_or=f.origin.nunique(); origins_all=sorted(f.origin.unique())
    f=f[f.step.isin([1,3,7])].copy(); f['h']=f.step
    f['tgt']=f.origin+pd.to_timedelta(f.h,unit='D')
    ic=cols.get_indexer(f.unique_id)
    f['harga_target']=A[idx.get_indexer(f.tgt),ic]; f['harga']=A[idx.get_indexer(f.origin),ic]
    f=f.dropna(subset=['harga_target','harga','pred']); rows[name]=f
    for h,g in f.groupby('h'):
        ae_m=(g.harga_target-g.pred).abs(); ae_b=(g.harga_target-g.harga).abs()
        d=(ae_b-ae_m).groupby(g.tgt).mean(); x=es.dm_test(d.to_numpy(),int(h))
        w=P[P.h==h].merge(g[['unique_id','origin','pred']].rename(columns={'unique_id':'uid','origin':'tanggal','pred':'p_sf'}),on=['uid','tanggal'])
        res.append(dict(model=name,h=h,n=len(g),n_tgl=len(d),mae_model=ae_m.mean(),mae_persist=ae_b.mean(),rasio=ae_m.mean()/ae_b.mean(),dm=x['stat'],p=2*stats.t.sf(abs(x['stat']),x['T']-1),
            n_irisan=len(w),mae_sf_irisan=(w.harga_target-w.p_sf).abs().mean(),mae_persist_irisan=(w.harga_target-w.harga).abs().mean(),mae_lgbm_irisan=(w.harga_target-w.pred).abs().mean()))
R=pd.DataFrame(res)
p=R.p.to_numpy(); o=np.argsort(p); m=len(p); holm=np.empty(m); run=0
for r,i in enumerate(o): run=max(run,min(1,(m-r)*p[i])); holm[i]=run
R['p_holm']=holm
pd.set_option('display.width',250); print(R.round(4).to_string())
dow=pd.Series([pd.Timestamp(x).day_name() for x in origins_all]).value_counts().reindex(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'])
print(dow.to_dict(), n_or, origins_all[0], origins_all[-1])
# per baris
e=rows['ETS'].rename(columns={'pred':'pred_ets'}); a=rows['ARIMA'].rename(columns={'pred':'pred_arima'})
Z=e[['unique_id','origin','h','tgt','harga','harga_target','pred_ets']].merge(a[['unique_id','origin','h','pred_arima']],on=['unique_id','origin','h'],how='outer')
Z[['komoditas','pasar']]=Z.unique_id.str.split('|',expand=True)
Z=Z.rename(columns={'origin':'tanggal_anchor','tgt':'tanggal_target','harga':'harga_anchor'})[['pasar','komoditas','tanggal_anchor','h','tanggal_target','harga_anchor','harga_target','pred_ets','pred_arima']]
Z.to_csv(str(OUT/'prediksi_ets_arima_per_baris.csv'),index=False)
R.to_pickle(str(OUT/'R_sf13.pkl')); dow.to_csv(str(OUT/'R_sf13_dow.csv')); print(len(Z))
