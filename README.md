# Bilas — laundry kiloan satu outlet

## Menjalankan di Windows

1. Klik dua kali **Mulai Bilas.cmd**. Alternatif dari folder proyek adalah `python -X utf8 server.py --open`.
2. Buka [dasbor lokal](http://127.0.0.1:18745/) di komputer yang menjalankan server. Biarkan terminal server terbuka selama bekerja. Gunakan Ctrl+C di terminal server untuk berhenti.
3. Pada pemakaian pertama, masukkan nama outlet, tarif, durasi, dan kata sandi pemilik. Simpan kata sandi di tempat aman. Belum tersedia fitur lupa kata sandi.
4. Cek kembali harga sebelum menerima pesanan. Pengaturan awal Rp8.000/kg, Rp3.000 per perjalanan, durasi 24 jam sejak timbang. Durasi memakai jam kalender termasuk hari libur. Jam ditampilkan dalam WIB.
5. Klik **Keluar** saat selesai. Sesi berakhir setelah 12 jam. Jika server berhenti, jalankan kembali langkah pertama.

Aplikasi memakai Python 3.11+ dengan SQLite dan pustaka standar. Server hanya mendengarkan di komputer ini. Tidak perlu npm, pip, layanan internet atau akun pihak ketiga. File HTML tidak menyimpan transaksi secara mandiri.

## Alur harian

- **Pesanan baru** menyimpan nama dan nomor HP. Untuk pelanggan lama, isi nomor dulu lalu pindah kolom agar nama dan alamat yang kosong terisi dari transaksi sebelumnya. Cek alamat sebelum lanjut.
- Pesanan langsung ditimbang di outlet. Pesanan jemput mendapat nomor lebih dahulu. Tulis nomor pada tas. Sesudah dijemput dan diterima di outlet, masukkan berat aktual lalu terbitkan nota.
- Harga memakai berat aktual sampai dua desimal kg, tanpa berat minimum komersial. Ongkos ditambahkan per arah. Pembulatan biaya dilakukan ke rupiah terdekat. Tarif baru hanya berlaku pada pesanan baru.
- **Koreksi berat** memerlukan alasan, menyimpan versi sebelumnya dan mempertahankan tenggat. Koreksi tersedia sebelum diantar atau diserahkan selama belum lunas. Beri tahu pelanggan jika ada perubahan.
- Tekan tombol tahap berikutnya setelah pekerjaan benar-benar dilakukan. Dasbor memeriksa ulang data setiap 30 detik saat tab aktif dan jendela detail ditutup. Peringatan muncul mulai dua jam sebelum tenggat dan 30 menit sebelum jemput.
- Di **Kurir**, catat kendala dan jadwal ulang bila perlu. Pesanan boleh dibatalkan sebelum dijemput. Saat serah terima, isi nama penerima. Konfirmasi terpisah diperlukan bila masih ada tagihan.
- **Catat lunas** hanya setelah uang diterima. Mendukung sekali pelunasan penuh. Pembayaran tidak diproses melalui bank. Belum tersedia cicilan, pembatalan pembayaran atau pengembalian dana.
- **Follow-up** menampilkan draf. Klik **Salin pesan**, periksa nomor dan kirim manual melalui WhatsApp. Setelah terkirim, tandai sudah dihubungi. Catat bila sudah dibalas. Bila belum ada respons atau jadwal, pengingat muncul satu kali setelah 24 jam sejak siap. Tidak ada pengiriman otomatis maupun pembacaan balasan WhatsApp.
- **Riwayat** berisi pesanan selesai dan dibatalkan. Pesanan selesai yang masih punya tagihan bisa dilunasi dari detailnya. Buka **Riwayat perubahan** untuk melihat catatan per pesanan.

## Data dan cadangan

Database operasional ada di `data/bilas.sqlite3`. Jangan hapus folder data. Simpan di akun Windows tepercaya. Database dan cadangan memuat informasi pelanggan dan tidak dienkripsi oleh aplikasi. Kata sandi disimpan sebagai hash dengan salt.

Klik **Cadangkan Bilas.cmd** atau jalankan `python -X utf8 server.py --backup`. Perintah ini menggunakan SQLite Backup API dan memeriksa integritas salinan di folder `backups`. Salin cadangan ke lokasi terpisah yang aman. Jangan menyalin file database utama saja saat server berjalan karena SQLite dapat menyimpan transaksi terbaru dalam file WAL.

Untuk pemulihan, hentikan server dan simpan seluruh folder data lama di lokasi aman. Buat folder data kosong, letakkan satu salinan cadangan di dalamnya dengan nama `bilas.sqlite3`, kemudian jalankan kembali server dan periksa transaksi terakhir.

## Batas versi lokal

Satu akun pemilik mengelola kelima menu, termasuk tugas kurir. Pembagian akses antarstaf, akses lintas perangkat, notifikasi latar belakang dan integrasi WhatsApp belum tersedia. Jangan meneruskan port ini ke internet. Diagram di `skema-laundry.html` menggambarkan rancangan, termasuk rencana fitur lanjutan.

## Pengujian

Jalankan `python -X utf8 -m unittest -v`. Pengujian menggunakan database sementara dan port tersendiri, termasuk pengujian transaksi bersamaan, sesi, tenggat, perubahan tarif, penjadwalan ulang, revisi dan cadangan.
