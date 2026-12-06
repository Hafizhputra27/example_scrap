"""
Pembanding model fondasi: Chronos-Bolt (amazon/chronos-bolt-small), zero-shot, tanpa melatih
ulang, pada walk-forward yang sama dengan evaluate_walkforward.py (4 fold x 60 hari).

Untuk setiap anchor t: konteks = harga (pasar x komoditas) sampai t (maks 400 hari, NaN
dibiarkan, dimasking oleh model), prediksi 7 hari, ambil median (q50) sebagai titik dan
q10/q90 sebagai interval. Tidak ada informasi setelah t yang masuk konteks. Model tidak
disetel pada data ini (korpus pra-latih Chronos tidak diketahui sepenuhnya: lihat catatan
di docs). Dibandingkan dengan persistence dan LightGBM produksi pada baris uji yang sama.

Keluar: models/chronos_prediksi_walkforward.csv (cache), models/hasil_chronos.csv,
        models/hasil_chronos_komoditas.csv, models/hasil_chronos_band.csv

Butuh: pip install torch chronos-forecasting (di luar requirements.txt, hanya eksperimen).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

BASE = Path(__file__).resolve().parent.parent
MODEL_ID = "amazon/chronos-bolt-small"
CTX = 400
HORIZONS = [1, 3, 7]
FOLD_DAYS, N_FOLD = 60, 4
CACHE = BASE / "models" / "chronos_prediksi_walkforward.csv"

# PENTING: torch dan lightgbm sama-sama memuat OpenMP; satu proses yang mengimpor keduanya
# segfault di macOS. Jadi: `--prediksi` (torch, tanpa lightgbm) dijalankan lebih dulu,
# lalu mode evaluasi (lightgbm, tanpa torch) membaca cache CSV.


def prediksi_chronos():
    import torch
    from chronos import BaseChronosPipeline

    pipe = BaseChronosPipeline.from_pretrained(MODEL_ID, device_map="cpu", dtype=torch.float32)
    d = pd.read_csv(BASE / "data" / "processed" / "harga_sayur_bersih.csv", parse_dates=["tanggal"])
    akhir = d["tanggal"].max()
    p = d.pivot_table(index="tanggal", columns=["pasar", "komoditas"], values="harga", dropna=False)
    p = p.reindex(pd.date_range(p.index.min(), p.index.max()))
    kolom = list(p.columns)
    mulai = akhir - pd.Timedelta(days=FOLD_DAYS * N_FOLD) - pd.Timedelta(days=8)
    anchors = [t for t in p.index if mulai <= t < akhir]
    rows = []
    for n, t in enumerate(anchors):
        i = p.index.get_loc(t)
        blok = p.iloc[max(0, i - CTX + 1): i + 1].to_numpy(dtype="float32")
        ctx = [torch.tensor(blok[:, j]) for j in range(blok.shape[1])]
        q, _ = pipe.predict_quantiles(ctx, prediction_length=7, quantile_levels=[0.1, 0.5, 0.9])
        q = q.numpy()
        for j, (pasar, kom) in enumerate(kolom):
            for h in HORIZONS:
                rows.append((t, pasar, kom, h, q[j, h - 1, 0], q[j, h - 1, 1], q[j, h - 1, 2]))
        if n % 40 == 0:
            print(f"anchor {n + 1}/{len(anchors)}", flush=True)
    out = pd.DataFrame(rows, columns=["tanggal", "pasar", "komoditas", "horizon", "q10", "q50", "q90"])
    out.to_csv(CACHE, index=False)
    return out


def main():
    if "--prediksi" in sys.argv:
        prediksi_chronos()
        return
    import evaluate_walkforward as ew
    from evaluasi_signifikansi import galat_fold, dm_test, holm, bh
    from evaluasi_band_latih import kuantil

    if not CACHE.exists():
        sys.exit("Jalankan dulu: python scripts/evaluasi_chronos.py --prediksi (butuh torch)")
    df, fitur, fitur_target = ew.muat_data("baseline")
    akhir = df["tanggal"].max()
    pred = pd.read_csv(CACHE, parse_dates=["tanggal"])

    glob, kom = [], []
    for h in HORIZONS:
        e = galat_fold("baseline", h, df, fitur, fitur_target)  # LightGBM produksi + persistence
        d = ew.bangun_direct(df, h, "baseline")[["tanggal", "tanggal_target", "pasar", "komoditas",
                                                  "harga", "harga_target"]]
        d["pasar"] = d["pasar"].astype(str)
        d["komoditas"] = d["komoditas"].astype(str)
        e = e.merge(d, on=["tanggal_target", "pasar", "komoditas"], how="left")
        ph = pred[pred["horizon"] == h].copy()
        e = e.merge(ph[["tanggal", "pasar", "komoditas", "q10", "q50", "q90"]],
                    on=["tanggal", "pasar", "komoditas"], how="left")
        e = e.dropna(subset=["q50"])
        e["e_chr"] = (e["harga_target"] - e["q50"]).abs()
        e["d_chr"] = e["e_base"] - e["e_chr"]        # positif = Chronos lebih baik dari persistence
        e["d_chr_lgb"] = e["e_model"] - e["e_chr"]   # positif = Chronos lebih baik dari LightGBM
        hari = e.groupby("tanggal_target")
        r_b = dm_test(hari["d_chr"].mean().to_numpy(), h)
        r_l = dm_test(hari["d_chr_lgb"].mean().to_numpy(), h)
        ub = e[e["berubah"]]
        cov = ((e["harga_target"] >= e["q10"]) & (e["harga_target"] <= e["q90"])).mean()
        glob.append(dict(
            horizon=h, n_obs=len(e), mae_chronos=e["e_chr"].mean(), mae_persistence=e["e_base"].mean(),
            mae_lightgbm=e["e_model"].mean(),
            rasio_chronos_persistence=e["e_chr"].mean() / e["e_base"].mean(),
            rasio_chronos_lightgbm=e["e_chr"].mean() / e["e_model"].mean(),
            rasio_hari_berubah=ub["e_chr"].mean() / ub["e_base"].mean(),
            dm_vs_persistence=r_b["stat"], p_vs_persistence=r_b["p"],
            dm_vs_lightgbm=r_l["stat"], p_vs_lightgbm=r_l["p"],
            fold_chronos_menang=int((e.groupby("fold")["d_chr"].mean() > 0).sum()),
            cakupan_q10_q90_harga=cov,
        ))
        for k, g in e.groupby("komoditas"):
            rk = dm_test(g.groupby("tanggal_target")["d_chr"].mean().to_numpy(), h)
            kom.append(dict(horizon=h, komoditas=k, n_obs=len(g),
                            rasio_mae=g["e_chr"].mean() / g["e_base"].mean(),
                            rata_d=rk["rata_d"], dm_stat=rk["stat"], p=rk["p"]))
    G = pd.DataFrame(glob)
    G["p_holm_vs_persistence"] = holm(G["p_vs_persistence"].fillna(1.0))
    K = pd.DataFrame(kom)
    K["p_holm"] = holm(K["p"].fillna(1.0))
    K["p_bh"] = bh(K["p"].fillna(1.0))
    K["chronos_menang_sig"] = (K["rata_d"] > 0) & (K["p_holm"] < 0.05)
    K["chronos_kalah_sig"] = (K["rata_d"] < 0) & (K["p_holm"] < 0.05)
    G.round(4).to_csv(ew.MODELS / "hasil_chronos.csv", index=False)
    K.round(4).to_csv(ew.MODELS / "hasil_chronos_komoditas.csv", index=False)

    # --- band: kuantil Chronos vs band empiris dari data latih (H+7, persen terhadap anchor)
    h7 = pd.read_csv(ew.DATA / "dataset_fitur_h7.csv", parse_dates=["tanggal", "tanggal_target"])
    h7["delta"] = (h7["harga_target"] - h7["harga"]) / h7["harga"] * 100
    h7["dekat_lebaran"] = h7["hari_ke_lebaran_target"].between(-7, 21)
    h7 = h7.dropna(subset=["delta"])
    p7 = pred[pred["horizon"] == 7]
    bagian = []
    for fold, mulai, selesai, mask in ew.folds(h7, "tanggal_target", akhir):
        test = h7[mask]
        train = h7[h7["tanggal_target"] <= mulai - pd.Timedelta(days=7)]
        b = kuantil(train)
        t = test.merge(b, on=["komoditas", "dekat_lebaran"], how="left") \
                .merge(p7[["tanggal", "pasar", "komoditas", "q10", "q90"]],
                       on=["tanggal", "pasar", "komoditas"], how="inner")
        t["fold"] = fold
        bagian.append(t)
    t = pd.concat(bagian, ignore_index=True).dropna(subset=["p10", "p90", "q10", "q90"])
    t["c10"] = (t["q10"] - t["harga"]) / t["harga"] * 100
    t["c90"] = (t["q90"] - t["harga"]) / t["harga"] * 100
    t["dalam_emp"] = t["delta"].between(t["p10"], t["p90"])
    t["dalam_chr"] = t["delta"].between(t["c10"], t["c90"])
    t["berubah"] = t["delta"] != 0

    def r(g, nama):
        ub = g[g["berubah"]]
        return dict(kelompok=nama, n=len(g),
                    cakupan_empiris=g["dalam_emp"].mean(), cakupan_chronos=g["dalam_chr"].mean(),
                    cakupan_empiris_berubah=ub["dalam_emp"].mean(), cakupan_chronos_berubah=ub["dalam_chr"].mean(),
                    lebar_empiris=(g["p90"] - g["p10"]).mean(), lebar_chronos=(g["c90"] - g["c10"]).mean())
    B = [r(t, "global")] + [r(g, f"fold{f}") for f, g in t.groupby("fold")]
    kb = [r(g, k) for k, g in t.groupby("komoditas")]
    B = pd.DataFrame(B + kb)
    B.round(4).to_csv(ew.MODELS / "hasil_chronos_band.csv", index=False)

    pd.set_option("display.width", 250)
    print(G.round(4).to_string(index=False))
    for h, g in K.groupby("horizon"):
        print(f"H+{h}: Chronos menang sig {int(g['chronos_menang_sig'].sum())}/25, "
              f"kalah sig {int(g['chronos_kalah_sig'].sum())}/25, rata-rata rasio MAE {g['rasio_mae'].mean():.3f}")
    print(B.head(5).round(3).to_string(index=False))
    print(f"komoditas: cakupan Chronos min {B.iloc[5:]['cakupan_chronos'].min():.3f} "
          f"max {B.iloc[5:]['cakupan_chronos'].max():.3f}; lebar Chronos rata2 {B.iloc[5:]['lebar_chronos'].mean():.2f} "
          f"vs empiris {B.iloc[5:]['lebar_empiris'].mean():.2f}")


if __name__ == "__main__":
    main()
