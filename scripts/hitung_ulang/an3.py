from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,str(BASE/'scripts'))
import numpy as np, pandas as pd
import evaluate_walkforward as ew
df,fitur,ft=ew.muat_data('baseline'); akhir=df.tanggal.max(); kol=fitur+ft
print('akhir',akhir.date())
f1=akhir-pd.Timedelta(days=240); f0s=f1-pd.Timedelta(days=60)
print('fold0 (target):',f0s.date(),'->',f1.date())
res=[]; test7=None
for h in (1,3,7):
    d=ew.bangun_direct(df,h,'baseline')
    tr=d[d.tanggal_target<=f0s-pd.Timedelta(days=h)]; te=d[(d.tanggal_target>f0s)&(d.tanggal_target<=f1)].copy()
    m=ew.latih(tr[kol],tr.harga_target-tr.harga); te['pred']=te.harga.to_numpy()+m.predict(te[kol])
    te['dekat']=te.hari_ke_lebaran_target.between(-7,21)
    for nm,g in (('semua',te),('dekat Lebaran',te[te.dekat]),('normal',te[~te.dekat])):
        if len(g)==0: continue
        mm=(g.harga_target-g.pred).abs().mean(); mb=(g.harga_target-g.harga).abs().mean()
        res.append(dict(h=h,subset=nm,n=len(g),hari=g.tanggal_target.nunique(),mae_model=mm,mae_persist=mb,sel=(mm/mb-1)*100,train_n=len(tr)))
    if h==7:
        tr7=tr.copy(); te7=te.copy()
R0=pd.DataFrame(res); print(R0.round(2).to_string())
# band fold0 (H+7): train-only quantiles per komoditas x dekat
def kuant(x):
    x=x.copy(); x['delta']=(x.harga_target-x.harga)/x.harga*100; x['dekat']=x.hari_ke_lebaran_target.between(-7,21)
    q=x.groupby(['komoditas','dekat'],observed=True)['delta'].quantile([.1,.9]).unstack(); q.columns=['p10','p90']; return q.reset_index()
def evalband(te,tr,label):
    te=te.copy(); te['delta']=(te.harga_target-te.harga)/te.harga*100; te['dekat']=te.hari_ke_lebaran_target.between(-7,21)
    t=te.merge(kuant(tr),on=['komoditas','dekat'],how='left').dropna(subset=['p10','p90'])
    t['dalam']=t.delta.between(t.p10,t.p90); t['lebar']=t.p90-t.p10; t['ub']=t.delta!=0
    t['wk']=t.lebar+10*np.maximum(t.p10-t.delta,0)+10*np.maximum(t.delta-t.p90,0)
    out=[]
    for nm,g in (('semua',t),('dekat Lebaran',t[t.dekat]),('normal',t[~t.dekat]),('dekat & berubah',t[t.dekat&t.ub]),('dekat & tetap',t[t.dekat&~t.ub])):
        if len(g): out.append(dict(skema=label,subset=nm,n=len(g),cakupan=g.dalam.mean(),lebar=g.lebar.mean(),winkler=g.wk.mean(),persen_nol=1-g.ub.mean()))
    return out
B=evalband(te7,tr7,'fold0 Lebaran'); 
# band pada 4 fold WF (jendela sama dgn walk-forward)
d7=ew.bangun_direct(df,7,'baseline'); allr=[]
for fold,mulai,selesai,mask in ew.folds(d7,'tanggal_target',akhir):
    te=d7[mask]; tr=d7[d7.tanggal_target<=mulai-pd.Timedelta(days=7)]
    allr.append(evalband(te,tr,f'fold{fold}')[0])
Bf=pd.DataFrame(B); print(Bf.round(4).to_string())
W4=pd.DataFrame(allr); print(W4.round(4).to_string())
# gabungan
tot=[];  
rows=[]
for fold,mulai,selesai,mask in ew.folds(d7,'tanggal_target',akhir):
    te=d7[mask].copy(); tr=d7[d7.tanggal_target<=mulai-pd.Timedelta(days=7)]
    te['delta']=(te.harga_target-te.harga)/te.harga*100; te['dekat']=te.hari_ke_lebaran_target.between(-7,21)
    t=te.merge(kuant(tr),on=['komoditas','dekat'],how='left'); rows.append(t)
T=pd.concat(rows).dropna(subset=['p10','p90']); T['dalam']=T.delta.between(T.p10,T.p90); T['lebar']=T.p90-T.p10; T['ub']=T.delta!=0
T['wk']=T.lebar+10*np.maximum(T.p10-T.delta,0)+10*np.maximum(T.delta-T.p90,0)
print('WF-window band gabungan n',len(T),'cakupan',T.dalam.mean().round(4),'lebar',T.lebar.mean().round(2),'wk',T.wk.mean().round(2),'persen nol',round(1-T.ub.mean(),4),
 'berubah n',int(T.ub.sum()),'cak',T[T.ub].dalam.mean().round(4),'lebar',T[T.ub].lebar.mean().round(2),'wk',T[T.ub].wk.mean().round(2),'tetap n',int((~T.ub).sum()),'wk',T[~T.ub].wk.mean().round(2),'lebar0',int((T.lebar==0).sum()))
pd.to_pickle(dict(R0=R0,Bf=Bf,W4=W4,Tband=T[['komoditas','pasar','tanggal','tanggal_target','delta','p10','p90','dalam','lebar','wk']]),str(OUT/'R_fold0.pkl'))
