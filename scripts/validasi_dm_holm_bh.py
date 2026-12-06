"""Validasi dm_test/holm/bh (evaluasi_signifikansi.py) terhadap statsmodels/scipy dan simulasi ukuran uji.
Butuh statsmodels (tidak ada di requirements.txt): pip install statsmodels. Jalankan: python scripts/validasi_dm_holm_bh.py"""
from pathlib import Path
import ast, numpy as np
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

src = (Path(__file__).resolve().parent / "evaluasi_signifikansi.py").read_text()
tree = ast.parse(src)
ns = {"np": np, "stats": stats}
for n in tree.body:
    if isinstance(n, ast.FunctionDef) and n.name in ("dm_test", "holm", "bh"):
        exec(compile(ast.Module([n], []), "sig", "exec"), ns)
dm_test, holm, bh = ns["dm_test"], ns["holm"], ns["bh"]
rng = np.random.default_rng(0)

# 1. Holm / BH vs statsmodels (m=75, dengan ikatan dan nilai ekstrem)
mx = 0
for _ in range(500):
    p = rng.uniform(size=75) ** rng.choice([1, 3, 8])
    p[:5] = p[5]  # ikatan
    p[5:8] = [0.0, 1.0, 1e-300]
    for f, m in ((holm, "holm"), (bh, "fdr_bh")):
        mx = max(mx, np.abs(f(p) - multipletests(p, method=m)[1]).max())
print(f"Holm/BH: selisih maks vs statsmodels = {mx:.2e}")

# 2. DM: statistik & p vs statsmodels HAC (Bartlett, lag=h) + HLN dari rumus terbitan
def ref(d, h):
    T = len(d)
    r = sm.OLS(d, np.ones(T)).fit(cov_type="HAC", cov_kwds=dict(maxlags=h, kernel="bartlett", use_correction=False))
    dm = r.params[0] / r.bse[0]
    hln = np.sqrt((T + 1 - 2 * h + h * (h - 1) / T) / T)
    return dm * hln, 2 * stats.t.sf(abs(dm * hln), T - 1)

mxs = mxp = 0
for h in (1, 3, 7):
    for T in (60, 238, 500):
        for _ in range(100):
            e = rng.standard_normal(T + h)
            d = np.convolve(e, np.ones(h) / h, "valid")[:T] + rng.choice([0, 0.1, 0.5])
            a, (s, p) = dm_test(d, h), ref(d, h)
            mxs = max(mxs, abs(a["stat"] - s)); mxp = max(mxp, abs(a["p"] - p))
print(f"DM: selisih maks statistik = {mxs:.2e}, p = {mxp:.2e}")

# 3. Ukuran uji di bawah H0 (selisih loss MA(h-1), rata-rata 0), T=238, nominal 5%
for h in (1, 3, 7):
    rej = 0; N = 4000
    for _ in range(N):
        e = rng.standard_normal(238 + h)
        d = np.convolve(e, np.ones(h) / h, "valid")[:238]
        rej += dm_test(d, h)["p"] < 0.05
    print(f"H0 h={h}: tolak {rej / N:.3f} (nominal 0.05)")

# 4. Ukuran uji untuk T kecil (kelompok Lebaran 29-31 hari), nominal 5% dan 1%
for h in (1, 3, 7):
    ps = np.array([dm_test(np.convolve(rng.standard_normal(30 + h), np.ones(h) / h, "valid")[:30], h)["p"] for _ in range(4000)])
    ps = ps[~np.isnan(ps)]
    print(f"H0 T=30 h={h}: tolak@5% {np.mean(ps < .05):.3f}, @1% {np.mean(ps < .01):.3f}")
