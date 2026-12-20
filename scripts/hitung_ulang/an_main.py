from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, json, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0,str(BASE/'scripts'))
import numpy as np, pandas as pd
from scipy import stats
import evaluasi_signifikansi as es
import lightgbm as lgb

P=pd.read_pickle(str(OUT/'wf_pred.pkl'))
P['ae_m']=(P.harga_target-P.pred).abs(); P['ae_b']=(P.harga_target-P.harga).abs()
P['seri']=P.komoditas+' | '+P.pasar
R={}
# ---- C1 fold summary
rows=[]
for (h,f),g in P.groupby(['h','fold']):
    rows.append(dict(h=h,fold=f,test_start=str(g.test_start.iloc[0].date()),test_end=str(g.test_end.iloc[0].date()),
        train_n=int(g.train_n.iloc[0]),n=len(g),mae_m=g.ae_m.mean(),mae_b=g.ae_b.mean(),
        sel=(g.ae_m.mean()/g.ae_b.mean()-1)*100,
        mape_m=(g.ae_m/g.harga_target).mean()*100,mape_b=(g.ae_b/g.harga_target).mean()*100))
C1=pd.DataFrame(rows); print(C1.round(2).to_string())
pool=[]
for h,g in P.groupby('h'):
    fs=C1[C1.h==h]
    pool.append(dict(h=h,n=len(g),mae_m=g.ae_m.mean(),mae_b=g.ae_b.mean(),rasio_pooled=g.ae_m.mean()/g.ae_b.mean(),
        rata2_fold_sel=fs.sel.mean(),rasio_rata2_fold=1+fs.sel.mean()/100,
        tetap=(g.harga_target==g.harga).mean()*100,
        rasio_berubah=g[g.harga_target!=g.harga].ae_m.mean()/g[g.harga_target!=g.harga].ae_b.mean(),
        fold_menang=int((fs.sel<0).sum())))
C1p=pd.DataFrame(pool); print(C1p.round(4).to_string())
# ---- C2 DM pooled with exact p
dmrows=[]
for h,g in P.groupby('h'):
    d=(g.ae_b-g.ae_m).groupby(g.tanggal_target).mean()
    r=es.dm_test(d.to_numpy(),h)
    pexact=2*stats.t.sf(abs(r['stat']),r['T']-1)
    dmrows.append(dict(h=h,T=r['T'],stat=r['stat'],p_kode=r['p'],p_exact=pexact,log10p=np.log10(pexact) if pexact>0 else -np.inf))
DM=pd.DataFrame(dmrows); print(DM.to_string())
# ---- C3 per-commodity DM, 75 family
kom=[]
for h,g in P.groupby('h'):
    for k,gk in g.groupby('komoditas'):
        d=(gk.ae_b-gk.ae_m).groupby(gk.tanggal_target).mean()
        r=es.dm_test(d.to_numpy(),h)
        kom.append(dict(h=h,komoditas=k,n=len(gk),T=r['T'],rata_d=r['rata_d'],stat=r['stat'],p=2*stats.t.sf(abs(r['stat']),r['T']-1),rasio=gk.ae_m.mean()/gk.ae_b.mean()))
K=pd.DataFrame(kom); K['p_holm']=es.holm(K.p); K['p_bh']=es.bh(K.p)
K['kalah']=(K.rata_d<0)&(K.p_holm<.05); K['menang']=(K.rata_d>0)&(K.p_holm<.05)
print(K.groupby('h').agg(kalah=('kalah','sum'),menang=('menang','sum'),rasio_mean=('rasio','mean'),pmax_holm=('p_holm','max')))
# ---- C4/C5 per-series
ser=[]
for (h,s),g in P.groupby(['h','seri']):
    d=(g.ae_b-g.ae_m).groupby(g.tanggal_target).mean()
    r=es.dm_test(d.to_numpy(),h)
    ser.append(dict(h=h,seri=s,komoditas=g.komoditas.iloc[0],pasar=g.pasar.iloc[0],n=len(g),T=r['T'],
        mae_m=g.ae_m.mean(),mae_b=g.ae_b.mean(),rMAE=g.ae_m.mean()/g.ae_b.mean() if g.ae_b.mean()>0 else np.nan,
        rata_d=r['rata_d'],stat=r['stat'],p=(2*stats.t.sf(abs(r['stat']),r['T']-1) if r['T']>=20 else np.nan),
        tetap=(g.harga_target==g.harga).mean()))
S=pd.DataFrame(ser)
for h in (1,3,7):
    m=S.h==h; ok=m&S.p.notna()
    S.loc[ok,'p_holm']=es.holm(S.loc[ok,'p'].to_numpy()); S.loc[ok,'p_bh']=es.bh(S.loc[ok,'p'].to_numpy())
S['kalah_sig']=(S.rata_d<0)&(S.p_holm<.05); S['menang_sig']=(S.rata_d>0)&(S.p_holm<.05)
S['model_lebih_baik']=S.mae_m<S.mae_b
print(S.groupby('h').agg(n_seri=('seri','count'),T_ok=('p','count'),menang_mae=('model_lebih_baik','sum'),kalah_sig=('kalah_sig','sum'),menang_sig=('menang_sig','sum'),median_rMAE=('rMAE','median')))
# per fold count series better
fb=[]
for (h,f,s),g in P.groupby(['h','fold','seri']):
    fb.append(dict(h=h,fold=f,seri=s,better=g.ae_m.mean()<g.ae_b.mean(),mae_m=g.ae_m.mean(),mae_b=g.ae_b.mean(),n=len(g)))
FB=pd.DataFrame(fb); print(FB.groupby(['h','fold']).agg(n_seri=('seri','count'),lebih_baik=('better','sum')).unstack().to_string())
# ---- C6 MASE scale, C7 rigidity per fold (train)
b=pd.read_csv(str(BASE/str(BASE/'data/processed/harga_sayur_bersih.csv')),parse_dates=['tanggal']).sort_values(['pasar','komoditas','tanggal'])
b['seri']=b.komoditas+' | '+b.pasar
piv=b.pivot(index='tanggal',columns='seri',values='harga')
tg=piv.index
folds_def={}
for h in (1,3,7):
    g=P[P.h==h]
    for f,gg in g.groupby('fold'):
        folds_def[(h,f)]=gg.test_start.iloc[0]
rows=[]
for (h,f),mulai in folds_def.items():
    cut=mulai-pd.Timedelta(days=h)   # tanggal_target <= cut  untuk train
    for s in piv.columns:
        x=piv[s]
        # pasangan latih: target date t+h <= cut ; anchor t = target-h
        xa=x; xt=x.shift(-h)
        tgt_dates=pd.Series(tg+pd.Timedelta(days=h),index=tg)
        m=xa.notna()&xt.notna()&(tgt_dates<=cut)
        n=int(m.sum())
        st=float((xa[m]==xt[m]).mean()) if n>0 else np.nan
        # skala MASE: |y_t - y_{t-1}| pada hari latih (t <= cut) bila kedua teramati
        x1=x.shift(1); m1=x.notna()&x1.notna()&(tg<=cut)
        sc=float((x[m1]-x1[m1]).abs().mean()) if m1.sum()>0 else np.nan
        rows.append(dict(h=h,fold=f,seri=s,pasangan_latih=n,s_h=st,skala_mase=sc,n_langkah=int(m1.sum())))
RG=pd.DataFrame(rows)
print(RG.groupby('h')[['s_h']].describe().round(3))
# MASE per series/fold: MAE model / skala; rMAE
FB2=FB.merge(RG[['h','fold','seri','s_h','skala_mase','pasangan_latih']],on=['h','fold','seri'],how='left')
FB2['MASE_model']=FB2.mae_m/FB2.skala_mase; FB2['MASE_pers']=FB2.mae_b/FB2.skala_mase
FB2['rMAE']=FB2.mae_m/FB2.mae_b
FB2.replace([np.inf,-np.inf],np.nan,inplace=True)
print(FB2.groupby('h')[['MASE_model','MASE_pers','rMAE']].median().round(3))
# ---- C8 Spearman
sp=[]
for h in (1,3,7):
    for f in (1,2,3,4):
        g=FB2[(FB2.h==h)&(FB2.fold==f)].dropna(subset=['s_h','rMAE'])
        r,p=stats.spearmanr(g.s_h,g.rMAE); sp.append(dict(h=h,fold=f,n=len(g),rho=r,p=p))
    # pooled across folds: per series average s_h (over folds) vs pooled rMAE
    g=FB2[FB2.h==h].groupby('seri').agg(s_h=('s_h','mean'),rMAE=('rMAE','mean')).dropna()
    r,p=stats.spearmanr(g.s_h,g.rMAE); sp.append(dict(h=h,fold='rata2',n=len(g),rho=r,p=p))
SP=pd.DataFrame(sp); print(SP.round(4).to_string())
# series where model wins (pooled)
W=S[S.model_lebih_baik].merge(RG[(RG.fold==4)][['h','seri','s_h']],on=['h','seri'])
print(W[['h','seri','mae_m','mae_b','rMAE','s_h']].round(3).to_string())
R['C1']=C1; R['C1p']=C1p; R['DM']=DM; R['K']=K; R['S']=S; R['FB2']=FB2; R['RG']=RG; R['SP']=SP; R['W']=W
pd.to_pickle(R,str(OUT/'R_main.pkl'))
