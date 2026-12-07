# Simulator

## Simulator Tabel IO Sulawesi Tenggara 2016 (`io-sultra/`)

Simulator interaktif berbasis tabel input-output (IO) Sulawesi Tenggara 2016, transaksi domestik atas dasar harga produsen (juta rupiah, BPS), 52 industri. Satu berkas HTML tanpa server: buka `io-sultra/index.html` di peramban. Semua perhitungan (matriks koefisien teknologi, kebalikan Leontief) berjalan di peramban.

Ada dua tab:

1. **Dampak output.** Menghitung ΔX = (I − A)⁻¹ · ΔF dari perubahan komponen permintaan akhir (persen), belanja input antara suatu industri (persen), atau tambahan ΔF langsung per industri (juta Rp). Menampilkan pengganda output, dampak langsung dan tidak langsung, grafik, serta tabel yang bisa disalin sebagai CSV.
2. **Inflasi dorongan biaya.** Model harga Leontief: harga satu atau beberapa sektor dinaikkan, lalu harga sektor lain menyesuaikan lewat struktur biayanya, Δp<sub>O</sub> = θ · (I − θ·A<sub>OO</sub>′)⁻¹ · A<sub>KO</sub>′ · Δp<sub>K</sub>. Sumbangan inflasi dihitung dengan bobot pangsa konsumsi rumah tangga di tabel IO. θ adalah tingkat penerusan kenaikan biaya ke harga jual.

### Cek ulang hasil

`io-sultra/cek_listrik.py` membaca data langsung dari `index.html` dan menghitung ulang contoh bawaan tab kedua, yaitu tarif listrik (I-28) naik 10% dengan penerusan biaya 100%:

```
cd simulators/io-sultra
python cek_listrik.py   # perlu numpy
```

Hasil yang diharapkan:

| Besaran | Nilai |
|---|---|
| Kenaikan harga Penyediaan Akomodasi (I-40) | +1,135% |
| Sumbangan inflasi total | 0,227 poin persen (langsung 0,136, tidak langsung 0,090) |

Skrip keluar dengan kode 0 jika hasilnya cocok dengan angka di atas.

### Asumsi dan batasan

- Model terbuka Leontief: koefisien tetap, tanpa kendala kapasitas, tanpa substitusi input. Pengganda output adalah tipe I (tanpa induksi pendapatan rumah tangga).
- Empat industri dengan output nol (I-08, I-09, I-12, I-34) diberi koefisien 0.
- Pada model harga, nilai tambah per unit dianggap tetap, sehingga pada θ = 100% hasilnya batas atas. Harga input impor tidak berubah. BBM tidak bisa disimulasikan karena I-12 (pengilangan migas) tidak berproduksi di Sultra.
- Bobot konsumsi IO berbeda dari diagram timbang IHK, jadi angka inflasi adalah perkiraan, bukan proyeksi resmi. Struktur biaya tahun 2016.
