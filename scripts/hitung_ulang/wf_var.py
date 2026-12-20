from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, time
sys.path.insert(0,str(BASE/'scripts'))
import numpy as np, pandas as pd
import evaluate_walkforward as ew
out={}
for varian in ('l1','l2'):
    df,fitur,fitur_target=ew.muat_data(varian)
    akhir=df.tanggal.max(); kol=fitur+fitur_target; rows=[]
    for h in (1,3,7):
        d=ew.bangun_direct(df,h,varian)
        for fold,mulai,selesai,mask in ew.folds(d,'tanggal_target',akhir):
            train=d[d.tanggal_target<=mulai-pd.Timedelta(days=h)]; test=d[mask]
            lam=gate=None
            if varian=='l2':
                b=ew.latih_l2(train,kol,'harga_target','harga')
                vc=train.tanggal_target.max()-pd.Timedelta(days=60); val=train[train.tanggal_target>vc]
                lam,gate=ew.pilih_l2(b,val,kol,'harga_target','harga')
                delta=ew.terapkan_l2(b,test,kol,'harga',lam,gate)
                aktif=(delta!=0).mean()
            else:
                m=ew.latih(train[kol],train.harga_target-train.harga); delta=m.predict(test[kol]); aktif=1.0
            o=test[['pasar','komoditas','tanggal','tanggal_target','harga','harga_target']].copy()
            o['pasar']=o.pasar.astype(str); o['komoditas']=o.komoditas.astype(str)
            o['pred']=test.harga.to_numpy()+delta; o['h']=h; o['fold']=fold; o['lam']=lam; o['gate']=gate; o['aktif']=aktif
            rows.append(o); print(varian,h,fold,len(test),lam,gate,round(aktif,3),flush=True)
    pd.concat(rows).to_pickle(str(OUT/f'wf_pred_{varian}.pkl'))
print('done')
