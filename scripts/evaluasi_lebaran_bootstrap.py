"""
Uji ulang fold Lebaran dengan moving block bootstrap (MBB) pada selisih galat harian,
karena DM Newey-West+HLN terlalu sering menolak pada T kecil dan h besar (lihat
docs/evaluasi-signifikansi-dan-band.md bagian 8).

Statistik: t Newey-West (lag h) dari selisih galat harian d = e_base - e_model (positif = model menang).
p dua sisi dari MBB terstudentisasi atas d yang dipusatkan (H0: rata-rata 0), panjang blok L in {3, 7, 10}
(sensitivitas), B = 10000. Disertakan p DM lama dan pengecekan ukuran MBB lewat simulasi H0.

Keluar: models/hasil_lebaran_bootstrap.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_walkforward as ew  # noqa: E402
from evaluasi_signifikansi import dm_test  # noqa: E402

HORIZONS = [1, 3, 7]
BLOK = [3, 7, 10]
B = 10000


def nw_t(M, h):
    """Statistik t Newey-West (Bartlett, lag h) per baris M (B, T)."""
    T = M.shape[1]
    mu = M.mean(1, keepdims=True)
    x = M - mu
    lrv = (x * x).sum(1) / T
    for k in range(1, h + 1):
        lrv += 2 * (1 - k / (h + 1)) * (x[:, k:] * x[:, :-k]).sum(1) / T
    return mu[:, 0] / np.sqrt(np.maximum(lrv, 1e-12) / T)


def mbb_p(d, h, L, rng, B=B):
    """p dua sisi MBB terstudentisasi: statistik NW di-bootstrap dari d yang dipusatkan.
    Versi tanpa studentisasi terbukti terlalu liberal pada T=30 (menolak 14-33% pada nominal 5%)."""
    d = np.asarray(d, float)
    T = len(d)
    L = min(L, T)
    t0 = nw_t(d[None], h)[0]
    x = d - d.mean()
    k = int(np.ceil(T / L))
    starts = rng.integers(0, T - L + 1, size=(B, k))
    idx = (starts[:, :, None] + np.arange(L)).reshape(B, -1)[:, :T]
    tb = nw_t(x[idx], h)
    return (np.sum(np.abs(tb) >= abs(t0)) + 1) / (B + 1)


def harian(df, fitur, fitur_target, akhir):
    kol = fitur + fitur_target
    mulai = akhir - pd.Timedelta(days=ew.FOLD_DAYS * (ew.N_FOLD + 1))
    selesai = akhir - pd.Timedelta(days=ew.FOLD_DAYS * ew.N_FOLD)
    for h in HORIZONS:
        d = ew.bangun_direct(df, h, "baseline")
        test = d[(d["tanggal_target"] > mulai) & (d["tanggal_target"] <= selesai)].copy()
        train = d[d["tanggal_target"] <= mulai - pd.Timedelta(days=h)]
        m = ew.latih(train[kol], train["harga_target"] - train["harga"])
        test["d"] = (test["harga_target"] - test["harga"]).abs() - (test["harga_target"] - (test["harga"] + m.predict(test[kol]))).abs()
        test["leb"] = test["hari_ke_lebaran_target"].between(-7, 21)
        for nama, g in [("normal", test[~test["leb"]]), ("dekat_lebaran", test[test["leb"]])]:
            yield h, nama, g.groupby("tanggal_target")["d"].mean().sort_index().to_numpy()


def cek_ukuran(rng, T=30, h=7, N=600):
    tol = {L: 0 for L in BLOK}
    for _ in range(N):
        d = np.convolve(rng.standard_normal(T + h), np.ones(h) / h, "valid")[:T]
        for L in BLOK:
            tol[L] += mbb_p(d, h, L, rng, B=1000) < 0.05
    return {L: v / N for L, v in tol.items()}


def main():
    rng = np.random.default_rng(42)
    df, fitur, fitur_target = ew.muat_data("baseline")
    rows = []
    for h, nama, d in harian(df, fitur, fitur_target, df["tanggal"].max()):
        r = dm_test(d, h)
        row = dict(horizon=h, kondisi=nama, n_hari=len(d), rata_d=d.mean(), dm=r["stat"], p_dm=r["p"])
        for L in BLOK:
            row[f"p_mbb_L{L}"] = mbb_p(d, h, L, rng)
        rows.append(row)
    res = pd.DataFrame(rows)
    res.round(4).to_csv(ew.MODELS / "hasil_lebaran_bootstrap.csv", index=False)
    pd.set_option("display.width", 200)
    print(res.round(4).to_string(index=False))
    for h in (3, 7):
        print(f"Ukuran MBB di H0 (T=30, h={h}, nominal 0,05):", cek_ukuran(rng, 30, h))


if __name__ == "__main__":
    main()
