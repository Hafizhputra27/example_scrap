from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,str(BASE/'scripts'))
import numpy as np, pandas as pd
import evaluate_walkforward as ew
df,fitur,ft=ew.muat_data('baseline'); akhir=df.tanggal.max(); kol=fitur+ft; rows=[]
for h in (1,3,7):
    d=ew.bangun_direct(df,h,'baseline')
    for fold,mulai,selesai,mask in ew.folds(d,'tanggal_target',akhir):
        tr=d[d.tanggal_target<=mulai-pd.Timedelta(days=h)]; te=d[mask]
        m=ew.latih(tr[kol],tr.harga_target-tr.harga,{'objective':'regression_l1'})
        o=te[['pasar','komoditas','tanggal','harga','harga_target']].copy(); o['pred']=te.harga.to_numpy()+m.predict(te[kol]); o['h']=h; o['fold']=fold
        o['pasar']=o.pasar.astype(str); o['komoditas']=o.komoditas.astype(str); rows.append(o); print(h,fold,flush=True)
pd.concat(rows).to_pickle(str(OUT/'wf_pred_l1pure.pkl'))
