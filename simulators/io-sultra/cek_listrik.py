"""Cek ulang contoh simulator: tarif listrik (I-28) naik 10%.

Membaca data tabel IO langsung dari index.html (konstanta `D`), lalu
menghitung model harga Leontief dengan cara yang sama seperti tab
"Inflasi dorongan biaya" di simulator:

    dp_O = theta * (I - theta * A_OO')^-1 * A_KO' * dp_K
    sumbangan inflasi = sum_i w_i * dp_i,  w = pangsa konsumsi RT

Hasil yang diharapkan (theta = 100%):
    harga Penyediaan Akomodasi (I-40)  naik +1,135%
    sumbangan inflasi total            0,227 poin persen

Jalankan:  python cek_listrik.py   (perlu numpy)
"""

import json
import re
import sys
from pathlib import Path

import numpy as np

HTML = Path(__file__).with_name("index.html")


def load_data(path):
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^const D = (\{.*?\});$", text, re.M)
    if not m:
        sys.exit("Konstanta D tidak ditemukan di " + str(path))
    return json.loads(m.group(1))


def price_shock(D, shocks, theta=1.0):
    """shocks: {indeks_sektor: kenaikan_harga_desimal}."""
    Z = np.array(D["Z"])
    X = np.array(D["X"])
    n = len(X)
    A = np.divide(Z, X, out=np.zeros_like(Z), where=X != 0)  # a_ij = z_ij / X_j

    K = sorted(shocks)
    O = [i for i in range(n) if i not in shocks]
    dpK = np.array([shocks[k] for k in K])

    direct = theta * A[np.ix_(K, O)].T @ dpK  # kenaikan biaya langsung
    M = np.eye(len(O)) - theta * A[np.ix_(O, O)].T
    dpO = np.linalg.solve(M, direct)

    dp = np.zeros(n)
    dp[K] = dpK
    dp[O] = dpO
    dir_full = np.zeros(n)
    dir_full[K] = dpK
    dir_full[O] = direct

    c = np.array([row[0] for row in D["FD"]])  # konsumsi rumah tangga
    w = c / c.sum()
    return dp, dir_full, w


def main():
    D = load_data(HTML)
    code = D["codes"]
    LISTRIK = code.index("I-28")
    HOTEL = code.index("I-40")

    dp, direct, w = price_shock(D, {LISTRIK: 0.10}, theta=1.0)
    contrib = w * dp
    infl = contrib.sum() * 100
    langsung = contrib[LISTRIK] * 100
    hotel = dp[HOTEL] * 100

    print("Skenario: harga I-28 Ketenagalistrikan +10%, penerusan biaya 100%")
    print(f"  Harga I-40 Penyediaan Akomodasi : {hotel:+.3f}%"
          f"  (langsung {direct[HOTEL]*100:+.3f}%)")
    print(f"  Sumbangan inflasi total         : {infl:.3f} poin persen")
    print(f"    langsung (dari listrik)       : {langsung:.3f}")
    print(f"    tidak langsung                : {infl - langsung:.3f}")

    print("\n  10 sektor lain dengan kenaikan harga terbesar:")
    order = sorted((i for i in range(len(dp)) if i != LISTRIK), key=lambda i: -dp[i])
    for i in order[:10]:
        print(f"    {code[i]}  {dp[i]*100:+.3f}%  {D['names'][i][:60]}")

    ok = round(hotel, 3) == 1.135 and round(infl, 3) == 0.227
    print("\nCOCOK dengan simulator." if ok else "\nTIDAK COCOK: periksa data atau rumus.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
