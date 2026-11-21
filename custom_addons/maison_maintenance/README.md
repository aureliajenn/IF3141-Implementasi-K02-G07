# maison_maintenance (Odoo 17.0)

Add-on kustomisasi untuk Sistem Maintenance Peralatan maison De La Sol.
Tidak mengubah kode inti Odoo (DR-01): hanya mewarisi model dan tampilan modul `maintenance`.

## Isi modul

| Fitur | Use case / kebutuhan | Letak di Odoo |
|---|---|---|
| Laporan kerusakan: waktu kejadian, lokasi, dampak | UC-06, D-04 | Form pekerjaan, tab Laporan Kerusakan |
| Hasil inspeksi, kondisi, temuan, tindakan, pelaksana internal/vendor | UC-04, D-05 | Form pekerjaan, tab Inspeksi dan Perbaikan |
| Konfirmasi peralatan siap dipakai + waktu konfirmasi | UC-04, STD | Form pekerjaan, tab Inspeksi dan Perbaikan |
| Biaya per pekerjaan (jenis, nominal, bukti) | UC-07, D-06 | Form pekerjaan, tab Biaya; Laporan > Biaya Pemeliharaan |
| Log perubahan status | D-08, CR-01 | Form pekerjaan, tab Riwayat Status |
| Aturan perpindahan status (7 status) | QR-01, STD | Otomatis saat status diubah |
| Status Terlambat otomatis + pengingat ke teknisi | UC-03, FR-03 | Penjadwal harian (cron) |
| Kondisi, ketersediaan, berisiko keselamatan pada peralatan | D-02, CR-05 | Form dan daftar Peralatan |
| Kandidat penggantian (batas perbaikan dapat diatur) | UC-08, GP-13, DR-04 | Laporan > Kandidat Penggantian; filter di Peralatan |
| Grup akses tambahan | UC-09, AR-07 | Pengaturan > Pengguna |

## Pemasangan

1. Salin folder `maison_maintenance` ke folder `addons` di samping `docker-compose.yml`.
2. `docker compose restart odoo`
3. Buka Odoo dengan `?debug=1`, masuk ke **Apps**, klik **Perbarui Daftar Apps**.
4. Hapus filter "Apps", cari **maison**, klik **Install**.

Untuk memperbarui setelah file diubah: restart Odoo, lalu di Apps buka modulnya dan klik **Upgrade**.

## Setelah terpasang

1. **Peran Status**: tujuh tahapan terisi otomatis berdasarkan namanya. Cek di Konfigurasi > Tahapan, kolom *Peran Status*.
2. **Mata uang**: ubah mata uang perusahaan ke IDR agar biaya tampil dalam Rupiah.
3. **Hak akses** (Pengaturan > Pengguna > tab Hak Akses):

| Pengguna | Hak |
|---|---|
| Koordinator, Manajer Maintenance | Maintenance: Equipment Manager (bawaan) |
| Teknisi Gedung 1 dan 2 | Maison: Pencatat Biaya Pemeliharaan |
| Purchasing | Maison: Pencatat Biaya + Maison: Manajemen (Lihat Semua) |
| Manajer Operasional, General Manager | Maison: Manajemen (Lihat Semua) |
| Head Bar, Head Chef | Maison: Pengguna Peralatan (Konfirmasi Kesiapan) |
| Manajer Restoran | Pengguna internal saja (hanya melihat laporannya sendiri) |

4. **Parameter** (Pengaturan > Teknis > Parameter Sistem):
   - `maison_maintenance.repair_threshold` = jumlah perbaikan sebelum menjadi kandidat penggantian (bawaan 2).
   - `maison_maintenance.reminder_days` = pengingat dikirim bila jadwal jatuh tempo dalam N hari (bawaan 1).

## Catatan

- Pengingat memakai pesan Odoo (chatter) ke teknisi. Email sungguhan baru terkirim bila server email sudah dikonfigurasi; di Odoo lokal, pengingat tampil di kotak masuk Odoo.
- Perpindahan status di kanban yang tidak sah akan ditolak dengan pesan kesalahan. Itu perilaku yang dimaksud.
- Pekerjaan berstatus Ditutup atau Dibatalkan tidak dapat dihapus, hanya diarsipkan (CR-01).
- **Penutupan pekerjaan (FR-05).** Dari Menunggu Verifikasi, Coordinator (Equipment Manager) menekan *Terima Verifikasi*
  atau *Tolak Verifikasi* (kembali ke Dalam Pengerjaan). Pengguna peralatan menekan *Konfirmasi Peralatan Siap*.
  Urutan keduanya bebas; selama salah satu belum ada, pekerjaan tetap Menunggu Verifikasi dengan penanda
  (menunggu verifikasi, konfirmasi, atau keduanya). Setelah keduanya tercatat (beserta pengguna dan waktunya),
  sistem otomatis memindahkan pekerjaan ke Ditutup. Setiap pengajuan baru ke Menunggu Verifikasi mereset keduanya.
- **Biaya (FR-07).** Bukti pengeluaran wajib. Biaya baru berstatus Menunggu Pemeriksaan sampai Coordinator menekan
  *Tandai Sudah Diperiksa*. Hanya biaya Sudah Diperiksa yang masuk Laporan > Biaya Pemeliharaan, total pekerjaan,
  dan total peralatan; sisanya tampil di Laporan > Biaya Menunggu Pemeriksaan.
- **Koreksi (CR-01).** Biaya yang sudah diperiksa atau pernah dikoreksi terkunci dan tidak bisa dihapus. Koreksi
  dicatat lewat tombol *Koreksi Biaya* (nominal atau jenis baru + alasan wajib). Nilai awal tidak ditimpa,
  nilai berlaku dihitung dari koreksi terakhir, dan biaya kembali Menunggu Pemeriksaan. Koreksi pekerjaan dicatat
  lewat tab Koreksi pada form pekerjaan (hanya mencatat; isi kolom pekerjaan tidak diubah otomatis).
- **Kandidat penggantian (FR-06).** Hanya perbaikan *korektif* berstatus Ditutup dan memiliki *Tindakan Perbaikan*
  yang dihitung. Peralatan menjadi kandidat bila jumlahnya mencapai batas (DR-04) dan masih rusak, dibuktikan laporan
  kerusakan baru atau hasil inspeksi terverifikasi setelah perbaikan ke-N. Bukti tampil di *Bukti Kondisi Terakhir*.
- Jenis pekerjaan (Korektif, Preventif, Inspeksi) mengikuti Tipe Pemeliharaan Odoo, dan dapat diubah menjadi Inspeksi
  untuk pekerjaan preventif berupa pemeriksaan.

## Data awal dan akun contoh

Saat addon dipasang, `data/master_data.xml` membuat tujuh tahapan, tim `Engineering & Maintenance`, dan kategori peralatan, sedangkan `data/sample_data.xml` membuat vendor, peralatan, pekerjaan, biaya, dan akun contoh (hanya untuk lokal; hapus dari `__manifest__.py` untuk produksi). Semua akun contoh memakai password `Maison2026!`.

| Peran | Login |
|---|---|
| Koordinator Maintenance | koordinator.mt@maisondelasol.test |
| Manajer Maintenance | manajer.mt@maisondelasol.test |
| Teknisi Gedung 1 / 2 | teknisi1@maisondelasol.test / teknisi2@maisondelasol.test |
| Head Bar / Head Chef | headbar@maisondelasol.test / headchef@maisondelasol.test |
| Manajer Restoran / Operasional | restoran@maisondelasol.test / operasional@maisondelasol.test |
| Purchasing / General Manager | purchasing@maisondelasol.test / gm@maisondelasol.test |
| Admin Sistem | admin.sistem@maisondelasol.test |

Upgrade ke 17.0.1.2.0 pada database lama mengikat rekaman yang sudah ada ke ID XML tersebut (`migrations/17.0.1.2.0/pre-migration.py`), sehingga tidak ada data ganda.
