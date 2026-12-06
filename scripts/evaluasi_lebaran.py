"""
Fold walk-forward tambahan yang memuat Lebaran 2026 (2026-03-21), supaya kondisi
"normal" vs "dekat Lebaran" (hari_ke_lebaran_target di -7..21, definisi sama dengan
rekomendasi_band_h7.py) bisa dievaluasi. Fold standar (4 x 60 hari terakhir) seluruhnya
jatuh setelah Lebaran 2026 sehingga 0 baris uji dekat Lebaran.

Fold 0 = 60 hari tepat sebelum fold 1 standar: target (akhir-300h, akhir-240h].
Train: tanggal_target <= awal fold - horizon (embargo), jadi hanya data sebelum fold
(termasuk Lebaran 2025 sebagai satu-satunya peristiwa Lebaran di data latih).

A. Titik: LightGBM produksi vs persistence per kondisi, DM (Newey-West + HLN).
B. Band H+7: kuantil p10-p90 dari data latih per (komoditas, kondisi) -> cakupan di uji,
   dibanding memakai band 'normal' untuk semua baris.

Keluar: models/hasil_lebaran.csv
Catatan: Chronos tidak dievaluasi di fold ini (cache prediksi hanya 248 anchor terakhir).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_walkforward as ew  # noqa: E402
from evaluasi_signifikansi import dm_test  # noqa: E402

HORIZONS = [1, 3, 7]


def titik(df, fitur, fitur_target, akhir):
    kol = fitur + fitur_target
    mulai = akhir - pd.Timedelta(days=ew.FOLD_DAYS * (ew.N_FOLD + 1))
    selesai = akhir - pd.Timedelta(days=ew.FOLD_DAYS * ew.N_FOLD)
    rows = []
    for h in HORIZONS:
        d = ew.bangun_direct(df, h, "baseline")
        test = d[(d["tanggal_target"] > mulai) & (d["tanggal_target"] <= selesai)].copy()
        train = d[d["tanggal_target"] <= mulai - pd.Timedelta(days=h)]
        m = ew.latih(train[kol], train["harga_target"] - train["harga"])
        test["pred"] = test["harga"] + m.predict(test[kol])
        test["e_m"] = (test["harga_target"] - test["pred"]).abs()
        test["e_b"] = (test["harga_target"] - test["harga"]).abs()
        test["leb"] = test["hari_ke_lebaran_target"].between(-7, 21)
        test["d"] = test["e_b"] - test["e_m"]
        for nama, g in [("normal", test[~test["leb"]]), ("dekat_lebaran", test[test["leb"]]), ("semua", test)]:
            if len(g) == 0:
                continue
            r = dm_test(g.groupby("tanggal_target")["d"].mean().to_numpy(), h)
            ub = g[g["harga_target"] != g["harga"]]
            rows.append(dict(analisis="titik", kondisi=nama, horizon=h, n=len(g),
                             n_hari=r["T"], mae_model=g["e_m"].mean(), mae_base=g["e_b"].mean(),
                             rasio=g["e_m"].mean() / g["e_b"].mean(),
                             persen_tetap=1 - len(ub) / len(g),
                             rasio_berubah=ub["e_m"].mean() / ub["e_b"].mean() if len(ub) else np.nan,
                             dm=r["stat"], p=r["p"], n_latih=len(train)))
    return rows, mulai, selesai


def band(akhir, mulai, selesai):
    d = pd.read_csv(ew.DATA / "dataset_fitur_h7.csv", parse_dates=["tanggal", "tanggal_target"])
    d["delta"] = (d["harga_target"] - d["harga"]) / d["harga"] * 100
    d["leb"] = d["hari_ke_lebaran_target"].between(-7, 21)
    d = d.dropna(subset=["delta"])
    test = d[(d["tanggal_target"] > mulai) & (d["tanggal_target"] <= selesai)]
    train = d[d["tanggal_target"] <= mulai - pd.Timedelta(days=7)]

    def kuant(df, kunci):
        q = df.groupby(kunci, observed=True)["delta"].quantile([0.10, 0.90]).unstack()
        q.columns = ["p10", "p90"]
        return q.reset_index()

    b_kond = kuant(train, ["komoditas", "leb"])
    b_norm = kuant(train[~train["leb"]], ["komoditas"]).rename(columns={"p10": "n10", "p90": "n90"})
    t = test.merge(b_kond, on=["komoditas", "leb"], how="left").merge(b_norm, on="komoditas", how="left")
    t = t.dropna(subset=["p10", "p90", "n10", "n90"])
    t["in_kond"] = t["delta"].between(t["p10"], t["p90"])
    t["in_norm"] = t["delta"].between(t["n10"], t["n90"])
    rows = []
    for nama, g in [("normal", t[~t["leb"]]), ("dekat_lebaran", t[t["leb"]])]:
        if len(g) == 0:
            continue
        ub = g[g["delta"] != 0]
        rows.append(dict(analisis="band_h7", kondisi=nama, horizon=7, n=len(g),
                         cakupan_band_kondisi=g["in_kond"].mean(), cakupan_band_normal=g["in_norm"].mean(),
                         cakupan_kondisi_berubah=ub["in_kond"].mean(), cakupan_normal_berubah=ub["in_norm"].mean(),
                         lebar_kondisi=(g["p90"] - g["p10"]).mean(), lebar_normal=(g["n90"] - g["n10"]).mean(),
                         n_latih_lebaran=int(train["leb"].sum())))
    # per komoditas pada kondisi dekat Lebaran (band kondisi)
    leb = t[t["leb"]]
    per = leb.groupby("komoditas").agg(n=("delta", "size"), cakupan=("in_kond", "mean"),
                                       cakupan_normal=("in_norm", "mean")).reset_index()
    return rows, per


def main():
    df, fitur, fitur_target = ew.muat_data("baseline")
    akhir = df["tanggal"].max()
    r1, mulai, selesai = titik(df, fitur, fitur_target, akhir)
    r2, per = band(akhir, mulai, selesai)
    res = pd.DataFrame(r1 + r2)
    res.round(4).to_csv(ew.MODELS / "hasil_lebaran.csv", index=False)
    per.round(4).to_csv(ew.MODELS / "hasil_lebaran_band_komoditas.csv", index=False)
    pd.set_option("display.width", 250)
    print(f"Fold 0: target ({mulai.date()}, {selesai.date()}]")
    print(res[res["analisis"] == "titik"].dropna(axis=1, how="all").round(3).to_string(index=False))
    print(res[res["analisis"] == "band_h7"].dropna(axis=1, how="all").round(3).to_string(index=False))
    print("Cakupan per komoditas (dekat Lebaran): min %.3f median %.3f max %.3f; n median %d" %
          (per["cakupan"].min(), per["cakupan"].median(), per["cakupan"].max(), per["n"].median()))


if __name__ == "__main__":
    main()
