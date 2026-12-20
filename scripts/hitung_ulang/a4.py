from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import pandas as pd, numpy as np
b=pd.read_csv(str(BASE/'data/processed/harga_sayur_bersih.csv'),parse_dates=['tanggal'])
b=b.sort_values(['pasar','komoditas','tanggal'])
o=b[b.harga.notna()]
# rounding
for m in (100,500,1000):
    print('kelipatan',m, round((o.harga%m==0).mean()*100,2))
print('kelipatan 500 per komoditas (min/max):')
x=o.groupby('komoditas').harga.apply(lambda s:(s%500==0).mean()*100); print(x.describe().round(1))
print(o.harga.describe())
# delta nol, hari kalender: pasangan (t, t+h) keduanya teramati
g=b.groupby(['pasar','komoditas'],observed=True)['harga']
for h in (1,3,7):
    t=g.shift(-h)
    m=b.harga.notna()&t.notna()
    d=(t-b.harga)[m]
    print(f'h={h} pasangan {m.sum()} persen delta nol {(d==0).mean()*100:.2f}  |delta|>0 median {d[d!=0].abs().median():.0f}')
# dengan hari anchor
for h in (1,):
    t=g.shift(-h); m=b.harga.notna()&t.notna()
    dd=(t-b.harga)[m]; dow=b.tanggal.dt.dayofweek[m]
    print((dd==0).groupby(dow).mean().round(3).to_dict(), dd.groupby(dow).size().to_dict())
# apakah ffill dari sumber? run-length of zero delta on weekends: anchor sabtu->minggu
# persentase delta H1 nol untuk Min->Sen dsb
