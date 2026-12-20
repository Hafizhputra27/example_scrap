from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, time
sys.path.insert(0,str(BASE/'scripts'))
import numpy as np, pandas as pd
import evaluate_walkforward as ew
varian='baseline'
df,fitur,fitur_target=ew.muat_data(varian)
akhir=df.tanggal.max(); print('akhir',akhir.date(),flush=True)
kol=fitur+fitur_target
rows=[]; scales=[]
for h in (1,3,7):
    d=ew.bangun_direct(df,h,varian)
    for fold,mulai,selesai,mask in ew.folds(d,'tanggal_target',akhir):
        t0=time.time()
        train=d[d.tanggal_target<=mulai-pd.Timedelta(days=h)]
        test=d[mask]
        m=ew.latih(train[kol],train.harga_target-train.harga)
        pred=test.harga.to_numpy()+m.predict(test[kol])
        o=test[['pasar','komoditas','tanggal','tanggal_target','harga','harga_target']].copy()
        o['pasar']=o.pasar.astype(str); o['komoditas']=o.komoditas.astype(str)
        o['pred']=pred; o['h']=h; o['fold']=fold; o['train_n']=len(train)
        o['test_start']=mulai; o['test_end']=selesai
        rows.append(o)
        print(h,fold,mulai.date(),selesai.date(),len(train),len(test),round(time.time()-t0,1),'s',flush=True)
pd.concat(rows).to_pickle(str(OUT/'wf_pred.pkl'))
print('done',flush=True)
