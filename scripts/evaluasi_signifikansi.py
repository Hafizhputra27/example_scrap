"""
Uji signifikansi model vs persistence pada walk-forward 4 fold x 60 hari
(harness yang sama dengan evaluate_walkforward.py; hiperparameter tetap, tidak ada
seleksi memakai test).

Per varian x horizon (dan per komoditas):
  d_t = rata-rata (|e_baseline| - |e_model|) pada tanggal_target t   (positif = model lebih baik)
  Diebold-Mariano (loss absolut) dengan varians jangka panjang Newey-West (Bartlett,
  lag = horizon) + koreksi Harvey-Leybourne-Newbold, p-value dua sisi t(T-1).
Koreksi uji berganda: Holm dan Benjamini-Hochberg di dalam keluarga uji
(satu varian, 25 komoditas x 3 horizon = 75 uji).

Pakai:  python3 scripts/evaluasi_signifikansi.py [--varian baseline|l2|semua]
Keluar: models/hasil_signifikansi.csv, models/hasil_signifikansi_komoditas.csv
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_walkforward as ew  # noqa: E402

HORIZONS = [1, 3, 7]


def galat_fold(varian, h, df, fitur, fitur_target):
    """Galat absolut per observasi di semua fold untuk satu varian x horizon."""
    akhir = df["tanggal"].max()
    kol = fitur + fitur_target
    d = ew.bangun_direct(df, h, varian)
    out = []
    for fold, mulai, selesai, mask in ew.folds(d, "tanggal_target", akhir):
        train = d[d["tanggal_target"] <= mulai - pd.Timedelta(days=h)]
        test = d[mask]
        if len(test) == 0 or len(train) < 1000:
            continue
        if varian == "l2":
            bundle = ew.latih_l2(train, kol, "harga_target", "harga")
            val_cut = train["tanggal_target"].max() - pd.Timedelta(days=60)
            val = train[train["tanggal_target"] > val_cut]
            lam, gate = ew.pilih_l2(bundle, val, kol, "harga_target", "harga")
            delta = ew.terapkan_l2(bundle, test, kol, "harga", lam, gate)
        else:
            m = ew.latih(train[kol], train["harga_target"] - train["harga"])
            delta = m.predict(test[kol])
        pred = test["harga"].to_numpy() + delta
        out.append(pd.DataFrame({
            "fold": fold,
            "tanggal_target": test["tanggal_target"].to_numpy(),
            "komoditas": test["komoditas"].astype(str).to_numpy(),
            "pasar": test["pasar"].astype(str).to_numpy(),
            "e_model": np.abs(test["harga_target"].to_numpy() - pred),
            "e_base": np.abs(test["harga_target"].to_numpy() - test["harga"].to_numpy()),
            "berubah": (test["harga_target"].to_numpy() != test["harga"].to_numpy()),
        }))
    return pd.concat(out, ignore_index=True)


def dm_test(d, h):
    """DM + Newey-West (lag h) + koreksi HLN. d: selisih loss harian (positif = model menang)."""
    d = np.asarray(d, dtype=float)
    d = d[~np.isnan(d)]
    T = len(d)
    if T < 20:
        return dict(T=T, rata_d=np.nan, stat=np.nan, p=np.nan)
    mu = d.mean()
    x = d - mu
    lrv = (x @ x) / T
    for k in range(1, h + 1):
        w = 1 - k / (h + 1)
        lrv += 2 * w * (x[k:] @ x[:-k]) / T
    lrv = max(lrv, 1e-12)
    dm = mu / np.sqrt(lrv / T)
    hln = np.sqrt((T + 1 - 2 * h + h * (h - 1) / T) / T)
    stat = dm * hln
    p = 2 * (1 - stats.t.cdf(abs(stat), df=T - 1))
    return dict(T=T, rata_d=mu, stat=stat, p=p)


def holm(p):
    p = np.asarray(p, dtype=float)
    m = len(p)
    o = np.argsort(p)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(o):
        run = max(run, (m - rank) * p[i])
        adj[i] = min(1.0, run)
    return adj


def bh(p):
    p = np.asarray(p, dtype=float)
    m = len(p)
    o = np.argsort(p)[::-1]
    adj = np.empty(m)
    run = 1.0
    for rank, i in enumerate(o):
        run = min(run, p[i] * m / (m - rank))
        adj[i] = run
    return adj


def analisis(varian):
    df, fitur, fitur_target = ew.muat_data(varian)
    glob, kom = [], []
    for h in HORIZONS:
        e = galat_fold(varian, h, df, fitur, fitur_target)
        e["d"] = e["e_base"] - e["e_model"]
        harian = e.groupby("tanggal_target")["d"].mean()
        r = dm_test(harian.to_numpy(), h)
        ub = e[e["berubah"]]
        glob.append(dict(
            varian=varian, horizon=h, n_obs=len(e), n_hari=r["T"],
            mae_model=e["e_model"].mean(), mae_base=e["e_base"].mean(),
            rasio_mae=e["e_model"].mean() / e["e_base"].mean(),
            persen_target_tetap=1 - e["berubah"].mean(),
            rasio_mae_hari_berubah=ub["e_model"].mean() / ub["e_base"].mean(),
            rata_d=r["rata_d"], dm_stat=r["stat"], p=r["p"],
            fold_model_menang=int((e.groupby("fold")["d"].mean() > 0).sum()),
        ))
        for k, g in e.groupby("komoditas"):
            hk = g.groupby("tanggal_target")["d"].mean()
            rk = dm_test(hk.to_numpy(), h)
            kom.append(dict(varian=varian, horizon=h, komoditas=k, n_obs=len(g),
                            mae_model=g["e_model"].mean(), mae_base=g["e_base"].mean(),
                            rasio_mae=g["e_model"].mean() / g["e_base"].mean(),
                            rata_d=rk["rata_d"], dm_stat=rk["stat"], p=rk["p"]))
    glob = pd.DataFrame(glob)
    kom = pd.DataFrame(kom)
    glob["p_holm"] = holm(glob["p"])
    kom["p_holm"] = holm(kom["p"].fillna(1.0))
    kom["p_bh"] = bh(kom["p"].fillna(1.0))
    kom["model_menang_sig"] = (kom["rata_d"] > 0) & (kom["p_holm"] < 0.05)
    kom["model_kalah_sig"] = (kom["rata_d"] < 0) & (kom["p_holm"] < 0.05)
    return glob, kom


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--varian", default="baseline", choices=["baseline", "l2", "semua"])
    ap.add_argument("--out", default=str(ew.MODELS / "hasil_signifikansi.csv"))
    ap.add_argument("--out-komoditas", default=str(ew.MODELS / "hasil_signifikansi_komoditas.csv"))
    a = ap.parse_args()
    vs = ["baseline", "l2"] if a.varian == "semua" else [a.varian]
    G, K = [], []
    for v in vs:
        g, k = analisis(v)
        G.append(g)
        K.append(k)
    G = pd.concat(G, ignore_index=True)
    K = pd.concat(K, ignore_index=True)
    G.round(4).to_csv(a.out, index=False)
    K.round(4).to_csv(a.out_komoditas, index=False)
    pd.set_option("display.width", 220)
    print(G.round(4).to_string(index=False))
    for (v, h), g in K.groupby(["varian", "horizon"]):
        print(f"{v} H+{h}: model menang signifikan (Holm<0,05) {int(g['model_menang_sig'].sum())}/25, "
              f"kalah signifikan {int(g['model_kalah_sig'].sum())}/25, "
              f"rata-rata rasio MAE {g['rasio_mae'].mean():.3f}")


if __name__ == "__main__":
    main()
