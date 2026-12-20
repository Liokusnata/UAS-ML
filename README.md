# Layanan Triase Kualitas Air

Aplikasi web lokal untuk mencatat hasil pengukuran sampel air dan mengirimkannya ke antrean tinjauan analis. Prediksi model adalah indikasi awal, bukan sertifikasi atau rekomendasi medis tentang kelayakan air minum.

## Framework dan arsitektur

Prototipe yang tersedia sebelumnya sudah menggunakan Streamlit, sehingga proyek ini mempertahankan Streamlit agar pekerjaan berfokus pada alur layanan. Aplikasi memakai pola MVC-setara yang sederhana: `app.py` menangani antarmuka/alur permintaan, `water_service.py` menjadi lapisan layanan dan otorisasi, SQLite menyimpan entitas, dan artefak dalam `model/` memasok prediksi.

Pastikan penggunaan Streamlit memenuhi ketentuan framework yang dipelajari pada mata kuliah dan konfirmasikan kepada dosen bila perlu.

## Dashboard web

Setelah masuk, menu di sidebar menyediakan ringkasan sampel, pengajuan/antrean sesuai peran, halaman analisis, serta halaman perbandingan Random Forest dan Logistic Regression. Kedua halaman model menampilkan metrik evaluasi aktual dan grafik perbandingan; Random Forest juga menampilkan permutation importance yang tersimpan. Analis dapat melihat seluruh sampel dan status tinjauan; warga hanya melihat sampel miliknya. Halaman analisis menampilkan heatmap korelasi, sebaran dan boxplot per parameter, nilai hilang, serta informasi model. Grafik analisis memakai dataset pelatihan, bukan hasil pengukuran warga. Korelasi bukan bukti sebab-akibat dan prediksi model bukan penetapan keamanan air.

## Kebutuhan

- Python 3.14 (lingkungan yang digunakan untuk verifikasi proyek ini)
- Paket dalam `requirements.txt`
- `water_potability.csv` untuk melatih ulang model

## Menyiapkan dan menjalankan

Jalankan perintah dari folder proyek di PowerShell:

```powershell
py -3.14 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe .\train.py
& .\.venv\Scripts\python.exe .\manage.py init-db
& .\.venv\Scripts\python.exe -m streamlit run .\app.py
```

Setelah aplikasi terbuka, buat akun warga melalui formulir pendaftaran. Buat akun analis dari terminal (kata sandi diminta secara tersembunyi, tidak ditulis ke repository):

```powershell
& .\.venv\Scripts\python.exe .\manage.py create-analyst analis
```

Skema idempoten ada di `schema.sql` dan diterapkan saat startup. Database default tersimpan di `app_data/water_service.sqlite3`. Untuk memilih lokasi lain, atur variabel lingkungan `WATER_APP_DB` sebelum menjalankan aplikasi maupun perintah administrasi:

```powershell
$env:WATER_APP_DB = 'C:\lokasi-lokal\water_service.sqlite3'
```

Untuk demonstrasi tanpa data lapangan, akun warga dapat menambahkan satu sampel sintetis:

```powershell
& .\.venv\Scripts\python.exe .\manage.py seed-demo warga
```

Sampel tersebut ditandai sebagai sintetis pada catatannya. Jangan masukkan nama, alamat, atau data pribadi nyata ke demonstrasi.

## Alur dan peran

1. Warga mendaftar, masuk, mengajukan sampel, dan melihat/memperbarui/menghapus pengajuan yang belum selesai ditinjau.
2. Sistem menyimpan pengukuran dan indikasi model bersama sampel. Pengajuan dengan kurang dari lima parameter atau skor yang dekat batas keputusan ditandai belum dapat ditentukan.
3. Analis masuk menggunakan akun yang dibuat lewat CLI, melihat semua sampel, lalu memberi status ditinjau atau perlu uji ulang beserta alasan.
4. Warga dapat memperbarui sampel yang diminta untuk diuji ulang; perubahan mengembalikannya ke antrean dan menghapus keputusan sebelumnya. Sampel yang sudah ditinjau final terkunci. Otorisasi diperiksa kembali di lapisan layanan/database, bukan hanya dengan menyembunyikan tombol.

## Pengujian

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Pengujian otomatis mencakup autentikasi dan penyimpanan hash, pemisahan akses dua peran, isolasi data pemilik, CRUD sampel/pengukuran, validasi input, status tinjauan, serta batas keputusan model.

## Bukti dan batasan

- [docs/PROJECT_EVIDENCE.md](docs/PROJECT_EVIDENCE.md): masalah, asumsi yang perlu diuji, alternatif desain, arsitektur/ERD, dan bukti teknis.
- [docs/USER_TESTING.md](docs/USER_TESTING.md): prosedur dan lembar ukur sebelum/sesudah untuk sedikitnya dua peserta.
- Hasil pengguna, efektivitas sebelum/sesudah, logbook, dan refleksi individu harus diisi berdasarkan kegiatan yang benar-benar dilakukan; repository ini tidak mengarang hasil tersebut.
- Model berasal dari dataset publik yang konteks pengukurannya tidak terdokumentasi lengkap. Jangan gunakan untuk menetapkan keamanan air konsumsi.

## Git dan rahasia

Repository mengabaikan `.venv/`, database lokal, serta berkas konfigurasi rahasia. Jangan menyimpan kata sandi, data pribadi, atau kredensial dalam source control.
