# Bukti proyek: Layanan Triase Kualitas Air

## Proposal ringkas

**Masalah dan pengguna.** Warga atau peserta simulasi yang memperoleh hasil uji air perlu menyimpan hasilnya dan meminta tindak lanjut analis. Prototipe awal hanya menerima nilai pada satu sesi; tidak ada riwayat pengajuan atau alur tinjauan.

**Asumsi awal (hipotesis, belum hasil observasi).** Pengguna membutuhkan satu tempat untuk mengirim beberapa parameter; analis membutuhkan antrean dengan status; skor model dapat membantu menentukan pengajuan yang perlu dilihat lebih dulu. Hipotesis ini harus diuji lewat observasi/wawancara dan uji tugas, bukan dianggap fakta.

**Kebutuhan/alur.** Warga mendaftar, mengirim hasil, memeriksa riwayat, dan mengubah/menghapus pengajuan sebelum tinjauan. Analis melihat semua pengajuan, memberi status dan alasan, lalu pengajuan terkunci. Minimal lima parameter dan skor yang cukup jauh dari ambang pun hanya menghasilkan indikasi model, bukan penetapan air aman.

**Framework/pola.** Streamlit dipertahankan dari prototipe yang telah ada; pastikan framework ini termasuk yang dipelajari/diizinkan dosen. Lapisan antarmuka `app.py`, layanan dan kontrol akses `water_service.py`, serta penyimpanan SQLite dan artefak model membentuk pemisahan setara MVC yang ringan.

**Alternatif desain.**

| Alternatif | Kelebihan | Kekurangan | Keputusan |
|---|---|---|---|
| A. Formulir triase satu halaman tanpa akun/riwayat | Cepat dibuat dan sesuai demo model awal | Tidak ada pemilik data, riwayat, peran, atau tindak lanjut | Ditolak sebagai produk akhir karena tidak memenuhi alur layanan dan akses |
| B. Pengajuan bersimpan dengan akun warga, antrean analis, dan status tinjauan | Riwayat dan tanggung jawab tindak lanjut jelas; otorisasi dapat diuji | Lebih banyak komponen dan perlu menjaga data lokal | Dipilih; dibuat sederhana dengan Streamlit + SQLite |

**Kontribusi di luar CRUD.** Alur “triase dengan zona belum dapat ditentukan”: ketika parameter kurang dari lima atau skor dekat 0.5 ± delta, sistem tidak menyatakan indikasi kelas dan mendorong pelengkapan data/uji laboratorium. Tinjauan analis menjadi langkah terpisah dari prediksi.

## Arsitektur dan ERD

```text
Browser
  -> app.py (Streamlit UI dan alur)
      -> water_service.py (validasi, autentikasi, otorisasi, transaksi)
          -> SQLite: users, samples, measurements, assessments
      -> model/model.joblib + model/meta.json (inferensi lokal)
```

```text
users (1) ───────< samples (1) ───────< measurements
  │                   │
  │                   └─────────────── assessments (0..1)
  └── reviewed_by ─── samples (0..1, analis peninjau)
```

- `users`: identitas login dan peran `citizen`/`analyst`; hash kata sandi PBKDF2-HMAC-SHA256 bersalt.
- `samples`: pemilik, lokasi/kode, catatan, status tinjauan, analis, dan waktu.
- `measurements`: satu baris per parameter per sampel; kunci sampel + parameter.
- `assessments`: skor model, indikasi kehati-hatian, dan kecukupan data per sampel.

## Validasi teknis yang dapat diulang

Perintah: `python -m unittest discover -s tests -v`.

| Skenario | Bukti otomatis |
|---|---|
| Kredensial benar/salah; kata sandi tidak disimpan sebagai teks biasa | `test_password_authentication_and_hash_storage` |
| Pendaftaran publik tidak memberi peran analis | `test_citizen_registration_cannot_create_analyst_role` |
| Warga hanya melihat miliknya, analis dapat melihat antrean | `test_samples_are_visible_only_to_owner_and_analyst` |
| Warga dilarang menyetujui sampel | `test_citizen_cannot_review_a_sample` |
| Analis meninjau dan sampel final terkunci | `test_analyst_can_review_and_locks_sample_from_edits` |
| Sampel uji ulang dapat diperbarui dan dikirim kembali | `test_requested_retest_can_be_updated_and_returns_to_queue` |
| Edit lokasi, catatan, parameter, dan skor | `test_update_changes_sample_and_measurements` |
| Hapus sampel menunggu dan data relasi | `test_delete_removes_pending_sample_and_related_records` |
| Nilai negatif, bukan angka-terbatas, pH di luar rentang, atau kosong | `test_invalid_measurement_inputs_are_rejected` |
| Lokasi kosong atau skor model di luar rentang | `test_invalid_location_and_assessment_score_are_rejected` |
| Uji ulang wajib memiliki alasan | `test_retest_requires_reason` |
| Analis tidak boleh membuat pengajuan warga | `test_analyst_cannot_submit_citizen_sample` |
| Ambang kecukupan dan zona skor tak pasti | `test_insufficient_or_uncertain_scores_do_not_decide` |

Skema awal berupa `schema.sql` idempoten `CREATE TABLE IF NOT EXISTS` yang diterapkan oleh `init_db()`; data sampel sintetis ditambahkan melalui `manage.py seed-demo USERNAME` setelah akun warga dibuat. Akun analis dibuat lokal dengan prompt tersembunyi, tidak ada kredensial default di source.

## Evaluasi model yang sudah tersedia

Pelatihan lokal yang dijalankan pada dataset publik berisi 3.276 baris dan sembilan fitur memilih Random Forest berdasarkan F1 validasi silang data latih (F1 CV 0.510). Evaluasi uji yang tercetak: accuracy 0.654, balanced accuracy 0.618, F1 0.505, ROC-AUC 0.660. Ini evaluasi model pada dataset tersebut, **bukan** uji kegunaan layanan atau bukti keamanan air Bengkulu. Data ini perlu validasi domain/laboratorium sebelum dipakai di luar demonstrasi.

## Bukti yang masih harus dikumpulkan kelompok

- Catat asumsi yang berubah setelah observasi/wawancara, dengan tanggal dan metode.
- Jalankan lembar uji pada [USER_TESTING.md](USER_TESTING.md) dengan sedikitnya dua calon pengguna/peserta simulasi, isi metrik awal dan sesudah, catat satu revisi nyata dan hasil uji ulang.
- Tambahkan nama/NPM, pembagian kontribusi, logbook harian, refleksi 200–300 kata per anggota, dan peer assessment berdasarkan bukti.
- Siapkan presentasi maksimal delapan slide: masalah/asumsi; temuan pengguna; alternatif; arsitektur/ERD; demo; pengujian; efektivitas dan revisi; refleksi/batasan.
- Dokumentasikan bantuan AI yang benar-benar dipakai dan verifikasi kode/izin dataset sebelum pengumpulan.
