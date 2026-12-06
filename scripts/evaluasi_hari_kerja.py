"""
Evaluasi walk-forward yang dibatasi pada HARI KERJA: baris dipakai hanya bila tanggal anchor
DAN tanggal target sama-sama Senin-Jumat. Tujuannya menguji apakah kekalahan model terhadap
persistence disebabkan harga akhir pekan yang dibawa dari hari Jumat (artefak pencatatan),
yang membuat baseline "persis benar" di banyak baris.

Dibandingkan: semua hari vs hari kerja saja, untuk LightGBM produksi dan Chronos-Bolt
(cache prediksi dari evaluasi_chronos.py, bila ada). Uji DM (Newey-West + HLN) pada selisih
galat harian; tambahan: persentase baris harga tetap dan rasio MAE pada baris yang berubah.

Keluar: models/hasil_hari_kerja.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_walkforward as ew  # noqa: E402
from evaluasi_signifikansi import galat_fold, dm_test  # noqa: E402

HORIZONS = [1, 3, 7]
CACHE = ew.MODELS / "chronos_prediksi_walkforward.csv"


def baris(e, nama, h, kolom_model, label):
    d = (e["e_base"] - e[kolom_model])
    hari = d.groupby(e["tanggal_target"]).mean()
    r = dm_test(hari.to_numpy(), h)
    ub = e[e["berubah"]]
    return dict(subset=nama, model=label, horizon=h, n=len(e), n_hari=r["T"],
                persen_tetap=1 - e["berubah"].mean(),
                mae_model=e[kolom_model].mean(), mae_base=e["e_base"].mean(),
                rasio=e[kolom_model].mean() / e["e_base"].mean(),
                rasio_berubah=ub[kolom_model].mean() / ub["e_base"].mean() if len(ub) else np.nan,
                dm=r["stat"], p=r["p"])


def hari_beku(ambang=0.95):
    """Tanggal di mana >= ambang dari sel (pasar x komoditas) berharga persis sama dengan kemarin
    (di antara pasangan non-NaN): kandidat hari tanpa pelaporan yang harganya dibawa dari kemarin."""
    d = pd.read_csv(ew.DATA / "harga_sayur_bersih.csv", parse_dates=["tanggal"])
    p = d.pivot_table(index="tanggal", columns=["pasar", "komoditas"], values="harga", dropna=False)
    p = p.reindex(pd.date_range(p.index.min(), p.index.max()))
    prev = p.shift(1)
    ok = p.notna() & prev.notna()
    sama = ((p == prev) & ok).sum(axis=1) / ok.sum(axis=1).replace(0, np.nan)
    return set(sama[sama >= ambang].index)


def main():
    beku = hari_beku()
    print(f"Hari beku (>=95% sel sama dengan kemarin): {len(beku)}")
    df, fitur, fitur_target = ew.muat_data("baseline")
    pred = pd.read_csv(CACHE, parse_dates=["tanggal"]) if CACHE.exists() else None
    rows = []
    for h in HORIZONS:
        e = galat_fold("baseline", h, df, fitur, fitur_target)
        e["tanggal"] = e["tanggal_target"] - pd.Timedelta(days=h)
        e["hari_kerja"] = (e["tanggal"].dt.dayofweek < 5) & (e["tanggal_target"].dt.dayofweek < 5)
        e["tanpa_beku"] = e["hari_kerja"] & ~e["tanggal"].isin(beku) & ~e["tanggal_target"].isin(beku)
        if pred is not None:
            d = ew.bangun_direct(df, h, "baseline")[["tanggal", "pasar", "komoditas", "harga", "harga_target"]]
            d["pasar"] = d["pasar"].astype(str)
            d["komoditas"] = d["komoditas"].astype(str)
            ph = pred[pred["horizon"] == h][["tanggal", "pasar", "komoditas", "q50"]]
            e = e.merge(d, on=["tanggal", "pasar", "komoditas"], how="left").merge(
                ph, on=["tanggal", "pasar", "komoditas"], how="left")
            e["e_chr"] = (e["harga_target"] - e["q50"]).abs()
        for nama, g in [("semua_hari", e), ("hari_kerja", e[e["hari_kerja"]]),
                        ("ada_akhir_pekan", e[~e["hari_kerja"]]),
                        ("hari_kerja_tanpa_beku", e[e["tanpa_beku"]])]:
            rows.append(baris(g, nama, h, "e_model", "lightgbm"))
            if pred is not None:
                gc = g.dropna(subset=["e_chr"])
                rows.append(baris(gc, nama, h, "e_chr", "chronos"))
    res = pd.DataFrame(rows)
    res.round(4).to_csv(ew.MODELS / "hasil_hari_kerja.csv", index=False)
    pd.set_option("display.width", 240)
    print(res.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
