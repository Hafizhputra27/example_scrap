from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,str(BASE/'scripts'))
import pandas as pd, numpy as np
from scipy import stats
import evaluasi_signifikansi as es
piv=pd.read_csv(str(Path(__file__).parent/'piv.csv'),index_col=0,parse_dates=True)
P=pd.read_pickle(str(OUT/'wf_pred.pkl')); P['uid']=P.komoditas+'|'+P.pasar
res=[]; rows={}
for name in ('ETS','ARIMA'):
    try: f=pd.read_csv(f'{OUT}/sf_{name}.csv',parse_dates=['origin'])
    except Exception: continue
    n_or=f.origin.nunique()
    f=f[f.step.isin([1,3,7])].copy(); f['h']=f.step
    f['tgt']=f.origin+pd.to_timedelta(f.h,unit='D')
    ic=piv.columns.get_indexer(f.unique_id); 
    f['harga_target']=piv.to_numpy()[piv.index.get_indexer(f.tgt),ic]
    f['harga']=piv.to_numpy()[piv.index.get_indexer(f.origin),ic]
    f['sn']=piv.to_numpy()[piv.index.get_indexer(f.tgt-pd.Timedelta(days=7)),ic]
    f=f.dropna(subset=['harga_target','harga','pred'])
    rows[name]=f
    for h,g in f.groupby('h'):
        ae_m=(g.harga_target-g.pred).abs(); ae_b=(g.harga_target-g.harga).abs()
        d=(ae_b-ae_m).groupby(g.tgt).mean(); x=es.dm_test(d.to_numpy(),int(h))
        res.append(dict(model=name,subset=f'26 origin ({n_or} selesai)',h=h,n=len(g),mae_model=ae_m.mean(),mae_persist=ae_b.mean(),rasio=ae_m.mean()/ae_b.mean(),dm=x['stat'],p=2*stats.t.sf(abs(x['stat']),x['T']-1)))
    # subset origin yang jatuh di jendela WF (target >= 10 Apr) + bandingkan LightGBM harian pd baris yang sama
    for h,g in f.groupby('h'):
        w=P[(P.h==h)]; w=w.merge(g[['unique_id','origin','pred']].rename(columns={'unique_id':'uid','origin':'tanggal','pred':'p_sf'}),on=['uid','tanggal'],how='inner')
        if len(w)==0: continue
        res.append(dict(model=name,subset='irisan dgn walk-forward (origin tiap 14 hari)',h=h,n=len(w),mae_model=(w.harga_target-w.p_sf).abs().mean(),mae_persist=(w.harga_target-w.harga).abs().mean(),rasio=(w.harga_target-w.p_sf).abs().mean()/(w.harga_target-w.harga).abs().mean(),dm=np.nan,p=np.nan,mae_lgbm=(w.harga_target-w.pred).abs().mean()))
R=pd.DataFrame(res); print(R.round(3).to_string()); R.to_pickle(str(OUT/'R_sf.pkl'))
