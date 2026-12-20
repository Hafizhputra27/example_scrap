# Lingkungan evaluasi dan hitung ulang (dicek 2026-12-20)

## Lingkungan hitung ulang (Mac)
- macOS 26.7.3, arm64. Python 3.12.13 (uv), venv `.venv-eval` (tidak di-commit).
- Paket: persis `requirements.lock` (`uv pip freeze` identik dengan lock), mis. lightgbm 4.7.0,
  pandas 3.1.2, numpy 2.5.5, scikit-learn 1.9.1, scipy 1.18.1.
- Lock itu berasal dari CI Linux x86_64, Python 3.12. LightGBM bisa menghasilkan pohon berbeda
  lintas platform (selisih MAE 3-7% menurut catatan di lock).
- ETS/ARIMA: statsforecast 2.1.1 di venv terpisah. Tidak dijalankan ulang.
- Urutan yang dijalankan: `build_dataset_horizon.py 7`, lalu `hitung_ulang/` a1, wf, an_band, an_main.

## Lingkungan lain (Mac sebelumnya, python 3.14.5 tanpa venv)
- chronos-forecasting dan torch: tidak ditemukan di mesin ini.
- Hasil Chronos (`models/hasil_chronos*.csv`) berasal dari lingkungan lain. Versi torch dan
  chronos-forecasting belum diketahui.

## Perbandingan dengan angka acuan naskah

| Besaran | Acuan | Hasil | Selisih | Status |
|---|---|---|---|---|
| SHA-256 data beku | 856bae1aecbf… | 856bae1aecbfc3eb…c6ec | 0 | Cocok |
| Baris data beku | 188.100 | 188.100 | 0 | Cocok |
| Rasio MAE LightGBM/persistence H+1 | 1,511 | 1,495 | -0,016 | Tidak cocok |
| Rasio MAE H+3 | 1,423 | 1,404 | -0,019 | Tidak cocok |
| Rasio MAE H+7 | 1,418 | 1,406 | -0,012 | Tidak cocok |
| Band p10-p90: n | 45.930 | 45.704 | -226 | Tidak cocok |
| Band: cakupan | 0,8727 | 0,8697 | -0,0030 | Tidak cocok |
| Band: lebar | 22,95% | 22,93% | -0,02 | Tidak cocok (hampir) |
| Band: Winkler | 36,22 | 36,35 | +0,13 | Tidak cocok |

Rasio MAE adalah `rasio_pooled` dari `an_main.py`. Selisihnya konsisten kecil (0,8-1,3%) dan arahnya
sama di tiga horizon. Kesimpulan kualitatif (model kalah dari persistence di semua horizon) tidak berubah.

### Penyebab yang paling mungkin (belum diuji)
- **Rasio MAE:** platform (macOS arm64 vs Linux x86_64 asal lock) dan/atau versi paket di
  lingkungan analisis asli yang tidak sama dengan lock. Seed sudah tetap (`random_state=42`), jadi
  seed bukan kandidat utama. Dugaan, belum diuji.
- **Band n:** `an_band.py` memakai `dataset_fitur_h7.csv` yang dibangun ulang lewat
  `build_dataset_horizon.py` (154.516 baris). Jumlah baris uji H+7 di `wf.py` adalah 45.930,
  sedangkan di `an_band.py` 45.704. Selisih 226 baris, kemungkinan dari `dropna(delta)` atau
  perbedaan snapshot `data/processed` pada branch ini dibanding data beku analisis. Belum ditelusuri.
- Cakupan, lebar, dan Winkler ikut bergeser karena n berbeda; tidak diperbaiki.
- Path: tidak jadi penyebab; semua path sudah diarahkan ke repo ini.
