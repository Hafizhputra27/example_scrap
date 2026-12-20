from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import pandas as pd, numpy as np, time, sys
from statsforecast import StatsForecast
from statsforecast.models import AutoETS, AutoARIMA
piv=pd.read_csv(str(Path(__file__).parent/'piv.csv'),index_col=0,parse_dates=True)
last=pd.Timestamp('2026-11-28'); origins=[last-pd.Timedelta(days=13*k) for k in range(27)][::-1]
models={'ETS':lambda:AutoETS(season_length=7),'ARIMA':lambda:AutoARIMA(season_length=1)}
for name in ('ETS','ARIMA'):
    out=[]; t0=time.time()
    for i,o in enumerate(origins):
        rows=[]
        for c in piv.columns:
            s=piv.loc[:o,c]
            if s.dropna().shape[0]<120 or pd.isna(s.iloc[-1]): continue   # anchor harus teramati
            s=s.ffill().dropna()
            rows.append(pd.DataFrame({'unique_id':c,'ds':s.index,'y':s.values}))
        df=pd.concat(rows)
        sf=StatsForecast(models=[models[name]()],freq='D',n_jobs=2)
        f=sf.forecast(df=df,h=7).reset_index()
        f['origin']=o; f['step']=f.groupby('unique_id').cumcount()+1; f=f.rename(columns={name if name!='ARIMA' else 'AutoARIMA':'pred','AutoETS':'pred'})
        out.append(f[['unique_id','origin','step','pred']])
        print(name,i+1,27,round(time.time()-t0),flush=True)
        pd.concat(out).to_csv(f'{OUT}/sf13_{name}.csv',index=False)
    print(name,'done',flush=True)
