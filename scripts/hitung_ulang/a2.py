from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import pandas as pd, numpy as np, json
raw=pd.read_csv(str(BASE/'data/raw/harga_sibapokting.csv'),parse_dates=['tanggal'])
bersih=pd.read_csv(str(BASE/'data/processed/harga_sayur_bersih.csv'),parse_dates=['tanggal'])
out={}
K=sorted(bersih.komoditas.unique()); P=sorted(bersih.pasar.unique())
print(len(K),len(P),bersih.tanggal.nunique(), len(bersih))
r25=raw[raw.komoditas.isin(K)]
out['raw25_rows']=len(r25); out['raw25_obs']=int(r25.harga.notna().sum())
out['clean_obs']=int(bersih.harga.notna().sum())
print(out)
# per komoditas: grid=9*836
g=9*836
tab=[]
for k in K:
    a=r25[r25.komoditas==k]; b=bersih[bersih.komoditas==k]
    tab.append(dict(komoditas=k, grid=g, obs_raw=int(a.harga.notna().sum()), obs_bersih=int(b.harga.notna().sum()),
        kosong_raw_pct=round(100*(1-a.harga.notna().sum()/g),2), kosong_bersih_pct=round(100*(1-b.harga.notna().sum()/g),2),
        n_dibuang=int(a.harga.notna().sum()-b.harga.notna().sum()),
        pasar_dgn_data=int((b.groupby('pasar').harga.apply(lambda s:s.notna().sum())>0).sum())))
T=pd.DataFrame(tab); print(T.to_string())
T.to_csv(str(OUT/'t_kom.csv'),index=False)
# per series
S=bersih.groupby(['komoditas','pasar']).harga.agg(obs=lambda s:s.notna().sum()).reset_index()
S['kosong_pct']=100*(1-S.obs/836)
print('series with data',(S.obs>0).sum(),'of',len(S)); print(S[S.obs==0])
print(S.kosong_pct.describe())
print('series >25% kosong:',(S.kosong_pct>25).sum())
print(S[S.kosong_pct>25].sort_values('kosong_pct').to_string())
S.to_csv(str(OUT/'t_series.csv'),index=False)
# series with few obs
print(S.sort_values('obs').head(20).to_string())
