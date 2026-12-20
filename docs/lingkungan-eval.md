# Lingkungan evaluasi dan hitung ulang (dicek 2026-12-20)

## Lingkungan hitung ulang (Mac)
- macOS 26.7.3, arm64. Python 3.12.13 (uv), venv `.venv-eval` (tidak di-commit).
- Paket: persis `requirements.lock` (`uv pip freeze` identik dengan lock), mis. lightgbm 4.7.0,
  pandas 3.1.2, numpy 2.5.5, scikit-learn 1.9.1, scipy 1.18.1.
- Lock itu berasal dari CI Linux x86_64, Python 3.12. LightGBM bisa menghasilkan pohon berbeda
  lintas platform (selisih MAE 3-7% menurut catatan di lock).
- ETS/ARIMA: statsforecast 2.1.1 di venv terpisah. Tidak dijalankan ulang.
- Urutan yang dijalankan: `build_dataset_horizon.py 7`, lalu `hitung_ulang/` a1, wf, an_band, an_main, an3.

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
| Band jendela walk-forward (`an3.py`): n | 45.930 | 45.930 | 0 | Cocok |
| Band: cakupan | 0,8727 | 0,8727 | 0 | Cocok |
| Band: lebar | 22,95% | 22,95% | 0 | Cocok |
| Band: Winkler | 36,22 | 36,22 | 0 | Cocok |

### Rasio MAE
Di macOS arm64 dengan Python 3.12, rasio MAE LightGBM vs persistence adalah 1,495 / 1,404 / 1,406
(H+1/H+3/H+7), dibanding acuan Linux x86_64 1,511 / 1,423 / 1,418. Selisih sekitar 1% disebabkan
platform atau versi paket (dugaan, tidak diuji terpisah). Seed sudah tetap (`random_state=42`).
Kesimpulan tidak berubah: model kalah dari persistence di semua horizon.

### Band p10-p90: dua skrip, dua konvensi
- Angka naskah (n = 45.930) berasal dari `an3.py`, memakai jendela walk-forward.
- `an_band.py` memakai konvensi lama (akhir fold = tanggal anchor terakhir) sehingga
  n = 45.704, cakupan 0,8697, lebar 22,93%, Winkler 36,35. Ini bukan galat hitung ulang; jangan
  dipakai sebagai angka naskah.

### Pemetaan keluaran ke skrip
| Keluaran | Skrip |
|---|---|
| Band per fold | `an3.py` |
| Fold Lebaran band | `an3.py` |
| Band jendela walk-forward gabungan | `an3.py` |
| Band konvensi lama (anchor terakhir) | `an_band.py` |
| Rasio MAE, DM, Holm/BH, Spearman | `an_main.py` |
