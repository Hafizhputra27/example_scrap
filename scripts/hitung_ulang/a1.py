from pathlib import Path; BASE=Path(__file__).resolve().parent.parent.parent; OUT=BASE/'models'/'hitung_ulang'; OUT.mkdir(parents=True,exist_ok=True)  # BASE seperti evaluasi_chronos.py
import pandas as pd, numpy as np
raw=pd.read_csv(BASE/'data/raw/harga_sibapokting.csv',parse_dates=['tanggal'])
FROZEN=pd.Timestamp('2026-12-05')
r=raw[raw.tanggal<=FROZEN]
print('raw<=frozen',len(r), r.tanggal.nunique(), r.tanggal.min().date(), r.tanggal.max().date())
print('observed',r.harga.notna().sum(), 'of', len(r))
# per date observed
od=r.groupby('tanggal').harga.apply(lambda s:s.notna().sum())
print('dates with zero observed',(od==0).sum(), 'min',od.min())
print(od.describe())
print(od[od<od.median()*0.8].head(20))
# by weekday observed share
r=r.assign(dow=r.tanggal.dt.dayofweek)
print(r.groupby('dow').harga.apply(lambda s:s.notna().mean()))
# commodity list
sayuran_inti=["BAWANG DAUN","BAWANG MERAH","BAWANG PUTIH BIASA","BAWANG SUMENEP","BAWANG BOMBAY","BAWANG MERAH BATU","CABE MERAH TANJUNG","CABE MERAH KERITING","CABE HIJAU BIASA","CABE RAWIT HIJAU","CABE RAWIT MERAH","SAYURAN BUNCIS","SAYURAN TOMAT","SAYURAN KOL/KUBIS","SAYURAN WORTEL","TOMAT HIJAU","JAGUNG MANIS","KENTANG DIENG","SAYURAN KENTANG LOKAL","KETELA POHON","UBI JALAR PUTIH","KACANG HIJAU","KACANG TANAH KUPAS","JERUK","PISANG"]
print(len(sayuran_inti), set(sayuran_inti)-set(r.komoditas.unique()))
# missing share per commodity (raw) all 88 names
m=r.groupby('komoditas').harga.apply(lambda s:s.isna().mean()).sort_values()
print(m.to_string())

# ---- cek file data beku: python a1.py [path_csv_beku]
import sys, hashlib
BEKU=Path(sys.argv[1] if len(sys.argv)>1 else BASE.parent/'PATANI-app/Claude outputs/data_beku_25komoditas_9pasar_2024-08-22_2026-12-05.csv')
SHA='856bae1aecbfc3eb281b1992abe590177d881358c1b9487d86dffcd2f775c6ec'; N=188100
h=hashlib.sha256(BEKU.read_bytes()).hexdigest(); n=len(pd.read_csv(BEKU))
print('sha256',h,'OK' if h==SHA else 'BEDA'); print('baris',n,'OK' if n==N else 'BEDA')
assert h==SHA and n==N
