"""
Perbandingan beberapa cara membuat band H+7 supaya tidak degenerat (lebar 0) pada komoditas
yang hampir tidak pernah berubah. Semua dihitung HANYA dari data latih per fold walk-forward
(embargo 7 hari), lalu diukur pada baris uji. Satuan: perubahan persen 7 hari.

Varian:
  empiris       : p10-p90 seluruh delta (cara sekarang).
  berubah       : p10-p90 hanya dari delta != 0, diperlebar agar memuat 0 (band "kalau bergerak").
  p05_p95       : p05-p95 seluruh delta.
  lebar_min     : empiris, tetapi bila lebar < LEBAR_MIN diperlebar simetris sampai LEBAR_MIN,
                  LEBAR_MIN = median |delta| non-nol komoditas itu (dari data latih).
Metrik: cakupan (semua baris, baris berubah), lebar rata-rata, dan Winkler interval score
(alpha=0,2; lebih kecil lebih baik; menghukum lebar dan luput sekaligus).

Keluar: models/hasil_band_alternatif.csv (global dan per komoditas x varian).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_walkforward as ew  # noqa: E402

H = 7
ALPHA = 0.2


def band_varian(train):
    rows = []
    for kom, g in train.groupby("komoditas", observed=True):
        d = g["delta"]
        nz = d[d != 0]
        p10, p90 = d.quantile(0.10), d.quantile(0.90)
        b = {"empiris": (p10, p90),
             "p05_p95": (d.quantile(0.05), d.quantile(0.95))}
        if len(nz) >= 20:
            b["berubah"] = (min(nz.quantile(0.10), 0.0), max(nz.quantile(0.90), 0.0))
            m = nz.abs().median()
        else:
            b["berubah"] = b["empiris"]
            m = 0.0
        lo, hi = p10, p90
        if hi - lo < m * 2:
            c = (lo + hi) / 2
            lo, hi = c - m, c + m
        b["lebar_min"] = (lo, hi)
        for v, (l, h) in b.items():
            rows.append({"komoditas": kom, "varian": v, "lo": l, "hi": h})
    return pd.DataFrame(rows)


def winkler(y, lo, hi):
    return (hi - lo) + (2 / ALPHA) * (np.maximum(lo - y, 0) + np.maximum(y - hi, 0))


def main():
    d = pd.read_csv(ew.DATA / f"dataset_fitur_h{H}.csv", parse_dates=["tanggal", "tanggal_target"])
    d["delta"] = (d["harga_target"] - d["harga"]) / d["harga"] * 100
    d = d.dropna(subset=["delta"])
    akhir = d["tanggal"].max()
    out = []
    for fold, mulai, selesai, mask in ew.folds(d, "tanggal_target", akhir):
        test = d[mask]
        train = d[d["tanggal_target"] <= mulai - pd.Timedelta(days=H)]
        b = band_varian(train)
        t = test.merge(b, on="komoditas", how="left")
        t["fold"] = fold
        out.append(t)
    t = pd.concat(out, ignore_index=True).dropna(subset=["lo", "hi"])
    t["dalam"] = t["delta"].between(t["lo"], t["hi"])
    t["berubah"] = t["delta"] != 0
    t["lebar"] = t["hi"] - t["lo"]
    t["winkler"] = winkler(t["delta"], t["lo"], t["hi"])

    def ring(g):
        ub = g[g["berubah"]]
        return pd.Series({"n": len(g), "cakupan": g["dalam"].mean(),
                          "cakupan_berubah": ub["dalam"].mean() if len(ub) else np.nan,
                          "lebar": g["lebar"].mean(), "winkler": g["winkler"].mean()})

    glob = t.groupby("varian").apply(ring, include_groups=False).reset_index()
    glob.insert(0, "komoditas", "SEMUA")
    kom = t.groupby(["komoditas", "varian"]).apply(ring, include_groups=False).reset_index()
    res = pd.concat([glob, kom], ignore_index=True)
    res.round(4).to_csv(ew.MODELS / "hasil_band_alternatif.csv", index=False)

    pd.set_option("display.width", 200)
    print(glob.round(3).to_string(index=False))
    degenerat = ["KACANG HIJAU", "KACANG TANAH KUPAS", "KETELA POHON", "PISANG", "UBI JALAR PUTIH"]
    print("\nLima komoditas berband lebar 0 (empiris):")
    print(kom[kom["komoditas"].isin(degenerat)].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
