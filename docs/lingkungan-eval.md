# Lingkungan evaluasi (Mac, dicek 2026-12-20)

Mesin: macOS, arm64, Python 3.14.5 (`python3 -m pip show chronos-forecasting torch`).

| Paket | Versi |
|---|---|
| chronos-forecasting | tidak ditemukan di mesin ini |
| torch | tidak ditemukan di mesin ini |

- `pip` tidak ada di PATH; pengecekan lewat `python3 -m pip`.
- Hasil Chronos-Bolt (`models/hasil_chronos*.csv`) dihasilkan di lingkungan lain, bukan di Mac ini.
- Lock LightGBM/pandas dll: `requirements.lock` (Linux x86_64, Python 3.12, CI).
- ETS/ARIMA: statsforecast 2.1.1 di venv terpisah.
