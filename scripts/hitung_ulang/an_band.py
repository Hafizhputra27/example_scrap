from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0,str(BASE/'scripts'))
import numpy as np, pandas as pd
import evaluate_walkforward as ew
import lightgbm as lgb
D=str(BASE/'data/processed')+'/'
# ---------- band H+7 per fold (replika evaluasi_band_latih + tambahan)
d=pd.read_csv(D+'dataset_fitur_h7.csv',parse_dates=['tanggal','tanggal_target'])
d['delta']=(d.harga_target-d.harga)/d.harga*100
d['dekat']=d.hari_ke_lebaran_target.between(-7,21)
d=d.dropna(subset=['delta'])
akhir=d.tanggal.max()
def kuant(df):
    q=df.groupby(['komoditas','dekat'],observed=True)['delta'].quantile([.1,.9]).unstack(); q.columns=['p10','p90']; return q.reset_index()
rows=[]
for f,mulai,selesai,mask in ew.folds(d,'tanggal_target',akhir):
    te=d[mask]; tr=d[d.tanggal_target<=mulai-pd.Timedelta(days=7)]
    t=te.merge(kuant(tr),on=['komoditas','dekat'],how='left'); t['fold']=f
    t['n_dekat_train']=int(tr.dekat.sum())
    rows.append(t)
T=pd.concat(rows,ignore_index=True)
print('rows uji',len(T),'tanpa band',T.p10.isna().sum())
T=T.dropna(subset=['p10','p90'])
T['dalam']=T.delta.between(T.p10,T.p90); T['lebar']=T.p90-T.p10; T['berubah']=T.delta!=0
a=.2
T['winkler']=T.lebar+(2/a)*np.maximum(T.p10-T.delta,0)+(2/a)*np.maximum(T.delta-T.p90,0)
T['nol']=(T.p10==0)&(T.p90==0)
def rg(g):
    ub=g[g.berubah]
    return pd.Series(dict(n=len(g),cakupan=g.dalam.mean(),lebar=g.lebar.mean(),winkler=g.winkler.mean(),
        n_berubah=len(ub),cakupan_berubah=ub.dalam.mean(),lebar_berubah=ub.lebar.mean(),winkler_berubah=ub.winkler.mean(),
        n_tetap=len(g)-len(ub),cakupan_tetap=g[~g.berubah].dalam.mean(),winkler_tetap=g[~g.berubah].winkler.mean(),
        persen_nol=1-g.berubah.mean(),baris_lebar_nol=int(g.nol.sum()),share_lebar_nol=g.nol.mean()))
G=pd.DataFrame([rg(T).rename('global')]+[rg(g).rename(f'fold{f}') for f,g in T.groupby('fold')])
print(G.round(4).T.to_string())
# kombinasi band lebar nol
bq=kuant(d[d.tanggal_target<=akhir-pd.Timedelta(days=60)])
bq['lebar']=bq.p90-bq.p10
print('band (komoditas,kondisi) total',len(bq),'lebar 0:',(bq.lebar==0).sum()); print(bq[bq.lebar==0])
print(T[T.nol].groupby('komoditas').size())
# ---------- Lebaran
print('baris dekat lebaran total h7:',d.dekat.sum(), 'tanggal target dekat:',d[d.dekat].tanggal_target.min().date(),d[d.dekat].tanggal_target.max().date())
for f,mulai,selesai,mask in ew.folds(d,'tanggal_target',akhir):
    te=d[mask]; print('fold',f,'uji dekat lebaran',int(te.dekat.sum()),'hari',te[te.dekat].tanggal_target.nunique(),' train dekat',int(d[d.tanggal_target<=mulai-pd.Timedelta(days=7)].dekat.sum()))
# fold 0 (Lebaran 2026): 60 hari sebelum fold1
f1=akhir-pd.Timedelta(days=240); f0s=f1-pd.Timedelta(days=60)
m0=(d.tanggal_target>f0s)&(d.tanggal_target<=f1); te=d[m0]; tr=d[d.tanggal_target<=f0s-pd.Timedelta(days=7)]
print('fold0',f0s.date(),f1.date(),'uji dekat',int(te.dekat.sum()),'hari dekat',te[te.dekat].tanggal_target.nunique(),'hari normal',te[~te.dekat].tanggal_target.nunique(),'latih dekat',int(tr.dekat.sum()),'latih total',len(tr))
# n obs dekat lebaran per komoditas (seluruh data H7 sampai cutoff 60 hari)
tr_all=d[d.tanggal_target<=akhir-pd.Timedelta(days=60)]
c=tr_all.groupby(['komoditas','dekat'],observed=True).size().unstack(); print(c.describe().round(0))
# ---------- band produksi (rekomendasi_band_h7.py) : median per komoditas
bp=pd.read_csv(str(BASE/'models/band_rekomendasi_7hari.csv')) if False else None
# ---------- nol delta share: variasi cakupan data
b=pd.read_csv(D+'harga_sayur_bersih.csv',parse_dates=['tanggal']).sort_values(['pasar','komoditas','tanggal'])
g=b.groupby(['pasar','komoditas'],observed=True)['harga']
for lim in ('2026-11-21','2026-12-05'):
    bb=b[b.tanggal<=lim]; gg=bb.groupby(['pasar','komoditas'],observed=True)['harga']
    out=[]
    for h in (1,3,7):
        t=gg.shift(-h); m=bb.harga.notna()&t.notna()
        out.append((h,int(m.sum()),round(float(((t-bb.harga)[m]==0).mean()*100),2)))
    print(lim,out)
# 84.8 : coba semua baris dataset_fitur dengan harga_lag1 (delta=harga-lag1)
for lim in ('2026-11-21','2026-12-05'):
    bb=b[b.tanggal<=lim].copy(); gg=bb.groupby(['pasar','komoditas'],observed=True)['harga']
    bb['d']=bb.harga-gg.shift(1); x=bb.dropna(subset=['d'])
    print(lim,'delta harian (t vs t-1) nol:',round((x.d==0).mean()*100,2),'n',len(x),'median|d|',x.d.abs().median())
# ---------- Q42 pasangan hilang
for h in (1,3,7):
    tot=len(b)-9*25*h
    t=g.shift(-h); m=b.harga.notna()&t.notna()
    print('h',h,'pasangan mungkin',tot,'valid',int(m.sum()),round(m.sum()/tot*100,1),'% ; anchor kosong',int(b.harga.isna().sum()),'target kosong (pasangan dgn anchor ada)',int((b.harga.notna()&t.isna()).sum()))
# Sabtu/Minggu anchor / target
