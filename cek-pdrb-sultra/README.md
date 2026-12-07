# Cek kelengkapan unggahan tabel PDRB triwulanan BPS kabupaten/kota Sulawesi Tenggara

Pengecekan suplemen (selain voting grup WA): apakah 16 tabel rilis PDRB Triwulan III 2026
(rilis 4 Desember 2026) sudah diunggah setiap BPS kabupaten/kota di menu
*Produk → Tabel Statistik → Neraca Ekonomi* (`/id/statistics-table?subject=531`),
lengkap dengan isi yang cocok dan bukti tangkapan layar.

## Isi folder

| File | Keterangan |
|---|---|
| `rilis/rilis_LU.xlsx` | Tabel rilis PDRB menurut lapangan usaha (17 kategori), sheet 7401–7472 |
| `rilis/rilis_PENG.xlsx` | Tabel rilis PDRB menurut pengeluaran (5 komponen), sheet 7401–7472 |
| `ekstrak_referensi.py` | Membaca kedua Excel → `referensi.json` |
| `referensi.json` | 17 wilayah × 16 tabel (T01–T16): judul rilis + angka Tw I–IV, Tahunan |

## 16 tabel (kode)

| Kode | Lapangan usaha | Kode | Pengeluaran |
|---|---|---|---|
| T01 | PDRB ADHB | T09 | PDRB ADHB |
| T02 | PDRB ADHK | T10 | PDRB ADHK |
| T03 | Distribusi ADHB | T11 | Distribusi ADHB |
| T04 | Laju pertumbuhan q-to-q | T12 | Laju pertumbuhan q-to-q |
| T05 | Laju pertumbuhan y-on-y | T13 | Laju pertumbuhan y-on-y |
| T06 | Laju pertumbuhan c-to-c | T14 | Laju pertumbuhan c-to-c |
| T07 | Sumber pertumbuhan y-on-y | T15 | Sumber pertumbuhan y-on-y |
| T08 | Sumber pertumbuhan c-to-c | T16 | Sumber pertumbuhan c-to-c |

## Kode wilayah dan subdomain website

| Kode | Wilayah | Subdomain | Kode | Wilayah | Subdomain |
|---|---|---|---|---|---|
| 7401 | Buton | butonkab | 7410 | Konawe Utara | konutkab |
| 7402 | Muna | munakab | 7411 | Kolaka Timur | koltimkab |
| 7403 | Konawe | konawekab | 7412 | Konawe Kepulauan | konkepkab |
| 7404 | Kolaka | kolakakab | 7413 | Muna Barat | munbarkab |
| 7405 | Konawe Selatan | konselkab | 7414 | Buton Tengah | butengkab |
| 7406 | Bombana | bombanakab | 7415 | Buton Selatan | buselkab |
| 7407 | Wakatobi | wakatobikab | 7471 | Kota Kendari | kendarikota |
| 7408 | Kolaka Utara | kolutkab | 7472 | Kota Baubau | baubaukota |
| 7409 | Buton Utara | buturkab | | | |

(Pemetaan kode ↔ wilayah sudah diverifikasi dari judul tabel tiap sheet.)

## Catatan teknis (status 7 Des 2026)

- Website `*.bps.go.id` dilindungi Cloudflare: dari container cloud selalu kena halaman
  cek keamanan ("Just a moment..."). Tangkapan layar harus diambil dari komputer pengguna.
- Web API resmi `webapi.bps.go.id` bisa diakses dari container. Key dikirim di URL
  (`.../key/<KEY>/`); header tidak diterima. Key dibaca dari environment variable `BPS_API_KEY`.
- Verifikasi awal: tabel T06 Kota Baubau di Excel identik dengan halaman website
  (PDRB c-to-c 7,26 / 6,40 / 5,11).

## Script

| File | Dijalankan di | Fungsi |
|---|---|---|
| `ekstrak_referensi.py` | mana saja | Excel rilis → `referensi.json` |
| `pencocokan.py` | (modul) | Daftar wilayah, klasifikasi judul, pembanding angka |
| `cek_api.py` | container / mana saja | Cek via Web API BPS → `hasil_api.json`, `rekap.xlsx` |
| `tangkap_layar.py` | **komputer pengguna** | Tangkapan layar + baca angka dari website → `bukti/`, `rekap_web.xlsx` |

Status: ✅ ada & angka cocok · ⚠️ ada tapi Tw III kosong / angka beda / isi belum terbaca · ❌ belum ditemukan · ❓ gagal dicek.

### Catatan Web API BPS
- Batas permintaan ketat (`RATE_LIMITED`, jeda 60 detik); script menunggu otomatis, satu putaran penuh ±30–60 menit.
- Tabel yang **baru diunggah** bisa sudah terdaftar di API tetapi isinya masih kosong
  (contoh: tabel LU Baubau diperbarui 7 Des 2026, API mengembalikan data kosong). Untuk tabel seperti itu,
  bukti isi diambil dari website lewat `tangkap_layar.py`.

### Menjalankan `tangkap_layar.py` di Windows
```
pip install playwright openpyxl requests
python tangkap_layar.py            (semua wilayah)
python tangkap_layar.py 7472       (satu wilayah)
```
Butuh Google Chrome terpasang (jika tidak ada: `playwright install chromium`).
Jika muncul cek keamanan Cloudflare, selesaikan di jendela browser; script menunggu.
