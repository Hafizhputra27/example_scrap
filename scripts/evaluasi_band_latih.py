"""
Band p10-p90 H+7 yang dihitung HANYA dari data latih, lalu diukur cakupannya pada data uji.

Untuk tiap fold walk-forward (sama dengan evaluate_walkforward.py: 4 x 60 hari pada
tanggal_target, embargo 7 hari): kuantil delta_pct_7hr per (komoditas, kondisi) dari baris
dengan tanggal_target <= awal_fold - 7 hari; cakupan = persen delta aktual yang jatuh di
[p10, p90] pada baris fold. Pembanding: band "bocor" (seluruh data, seperti
rekomendasi_band_h7.py) pada baris uji yang sama.

Keluar: models/hasil_band_latih_komoditas.csv (per komoditas x kondisi),
        models/hasil_band_latih_ringkas.csv (per fold dan global).
Nominal cakupan p10-p90 = 80%. Interval Wilson 95% dihitung dengan n sebagai jumlah baris
(autokorelasi antar pasar/hari membuatnya terlalu sempit: baca sebagai batas bawah ketidakpastian).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_walkforward as ew  # noqa: E402

H = 7
NOMINAL = 0.80


def kuantil(df):
    g = df.groupby(["komoditas", "dekat_lebaran"], observed=True)["delta"]
    q = g.quantile([0.10, 0.90]).unstack()
    q.columns = ["p10", "p90"]
    return q.reset_index()


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    r = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - r, c + r


def main():
    d = pd.read_csv(ew.DATA / "dataset_fitur_h7.csv", parse_dates=["tanggal", "tanggal_target"])
    d["delta"] = (d["harga_target"] - d["harga"]) / d["harga"] * 100
    d["dekat_lebaran"] = d["hari_ke_lebaran_target"].between(-7, 21)
    d = d.dropna(subset=["delta"])
    akhir = d["tanggal"].max()
    bocor = kuantil(d).rename(columns={"p10": "p10_bocor", "p90": "p90_bocor"})

    hasil = []
    for fold, mulai, selesai, mask in ew.folds(d, "tanggal_target", akhir):
        test = d[mask]
        train = d[d["tanggal_target"] <= mulai - pd.Timedelta(days=H)]
        b = kuantil(train)
        t = test.merge(b, on=["komoditas", "dekat_lebaran"], how="left") \
                .merge(bocor, on=["komoditas", "dekat_lebaran"], how="left")
        t["fold"] = fold
        t["dalam_latih"] = t["delta"].between(t["p10"], t["p90"])
        t["dalam_bocor"] = t["delta"].between(t["p10_bocor"], t["p90_bocor"])
        t["lebar_latih"] = t["p90"] - t["p10"]
        t["berubah"] = t["delta"] != 0
        hasil.append(t)
    t = pd.concat(hasil, ignore_index=True)
    t = t.dropna(subset=["p10", "p90"])

    def ringkas(g):
        n = len(g)
        k = int(g["dalam_latih"].sum())
        lo, hi = wilson(k, n)
        ub = g[g["berubah"]]
        return pd.Series({
            "n": n,
            "cakupan_latih": k / n,
            "wilson_lo": lo, "wilson_hi": hi,
            "cakupan_bocor": g["dalam_bocor"].mean(),
            "cakupan_latih_hanya_berubah": ub["dalam_latih"].mean() if len(ub) else np.nan,
            "n_berubah": len(ub),
            "persen_delta_nol": 1 - g["berubah"].mean(),
            "lebar_band_rata2": g["lebar_latih"].mean(),
        })

    kom = t.groupby(["komoditas", "dekat_lebaran"], observed=True).apply(ringkas, include_groups=False).reset_index()
    kom["kondisi"] = np.where(kom["dekat_lebaran"], "dekat_lebaran", "normal")
    kom = kom.drop(columns="dekat_lebaran")
    kom.round(4).to_csv(ew.MODELS / "hasil_band_latih_komoditas.csv", index=False)

    rows = []
    for nama, g in [("global", t)] + [(f"fold{f}", x) for f, x in t.groupby("fold")] + \
                   [("normal", t[~t["dekat_lebaran"]]), ("dekat_lebaran", t[t["dekat_lebaran"]])]:
        if len(g) == 0:
            continue
        r = ringkas(g)
        r["cakupan"] = nama
        rows.append(r)
    ring = pd.DataFrame(rows)
    ring = ring[["cakupan"] + [c for c in ring.columns if c != "cakupan"]]
    ring.round(4).to_csv(ew.MODELS / "hasil_band_latih_ringkas.csv", index=False)

    pd.set_option("display.width", 220)
    print(ring.round(3).to_string(index=False))
    kn = kom[kom["kondisi"] == "normal"].sort_values("cakupan_latih")
    print("\nCakupan per komoditas (kondisi normal, band dari data latih):")
    print(kn[["komoditas", "n", "cakupan_latih", "wilson_lo", "wilson_hi", "cakupan_bocor",
              "cakupan_latih_hanya_berubah", "persen_delta_nol"]].round(3).to_string(index=False))
    print(f"\nKomoditas di bawah 70%: {(kn['cakupan_latih'] < 0.70).sum()}; "
          f"di atas 90%: {(kn['cakupan_latih'] > 0.90).sum()}; "
          f"selisih rata-rata bocor-latih: {(kn['cakupan_bocor'] - kn['cakupan_latih']).mean():.4f}")


if __name__ == "__main__":
    main()
