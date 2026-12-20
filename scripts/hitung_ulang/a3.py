from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import pandas as pd, numpy as np
raw=pd.read_csv(str(BASE/'data/raw/harga_sibapokting.csv'),parse_dates=['tanggal'])
b=pd.read_csv(str(BASE/'data/processed/harga_sayur_bersih.csv'),parse_dates=['tanggal'])
K=sorted(b.komoditas.unique())
# --- Q21: which rule removed
df=raw[raw.komoditas.isin(K)].copy()
df['tanggal']=pd.to_datetime(df.tanggal); df['harga']=pd.to_numeric(df.harga,errors='coerce')
df=df.sort_values(['tanggal','pasar','komoditas']).reset_index(drop=True)
em=df.groupby('komoditas')['harga'].transform(lambda s:s.expanding(min_periods=30).median())
prev=em.groupby(df.komoditas).shift(1)
med=prev.groupby([df.komoditas,df.tanggal]).transform('first')
hist_ok=df.harga.between(med*0.25,med*4)|med.isna()
hard_ok=df.harga.between(500,500000)
v=df.harga.notna()
only_hist=(~hist_ok)&hard_ok&v
only_hard=(~hard_ok)&hist_ok&v
both=(~hist_ok)&(~hard_ok)&v
print('removed total',(v&~(hist_ok&hard_ok)).sum(),'only 0.25-4x:',only_hist.sum(),'only 500-500k:',only_hard.sum(),'both:',both.sum())
rm=df[v&~(hist_ok&hard_ok)]
print(rm.groupby('pasar').size().sort_values(ascending=False))
print(rm.groupby('komoditas').size().sort_values(ascending=False).head(8))
print(rm.sort_values('harga').assign(med=med[rm.index]).head(10)[['tanggal','pasar','komoditas','harga','med']])
print(rm.sort_values('harga').assign(med=med[rm.index]).tail(10)[['tanggal','pasar','komoditas','harga','med']])
# values removed that are <500 or >500000
print('harga<500:',(df.harga<500).sum(),' >500000:',(df.harga>500000).sum(), ' zero:',(df.harga==0).sum())
# --- Q14 pasar reporting over time
r=raw[raw.komoditas.isin(K)]
r=r.assign(ym=r.tanggal.dt.to_period('Q'))
pt=r.groupby(['pasar','ym']).harga.apply(lambda s:s.notna().mean()).unstack()
print((pt*100).round(0).to_string())
for p,g in r.groupby('pasar'):
    o=g[g.harga.notna()]
    print(p,o.tanggal.min().date(),o.tanggal.max().date(), 'tgl dengan data',o.tanggal.nunique())
# tanggal tanpa data sama sekali (25 kom)
d=r.groupby('tanggal').harga.apply(lambda s:s.notna().sum())
print('tanggal 0 data:',d[d==0].index.strftime('%Y-%m-%d').tolist())
# dates fewer than 3 markets
dm=r[r.harga.notna()].groupby('tanggal').pasar.nunique().reindex(sorted(r.tanggal.unique())).fillna(0)
print('pasar melapor per tanggal:',dm.describe()); print((dm==0).sum(), (dm<=3).sum())
print(dm.groupby(dm.index.dayofweek).mean())
