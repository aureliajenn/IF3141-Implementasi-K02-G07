# Rawatin — Sistem Maintenance Peralatan maison De La Sol

| | |
|---|---|
| **Kelompok** | G07 — EnamTujuh\[6\]\[7\] IbuLemparSendal,Infokan Ordal |
| **Kelas** | K02 |
| **Nama Sistem** | Rawatin — Sistem Maintenance Peralatan |
| **Perusahaan** | maison De La Sol |

## Anggota Kelompok

| No | Nama | NIM |
|---|---|---|
| 1 | Juan Oloando Simanungkalit | 13524032 |
| 2 | Nathan Adhika Santosa | 13524041 |
| 3 | Narendra Dharma Wistara M. | 13524044 |
| 4 | Aurelia Jennifer Gunawan | 13524089 |
| 5 | Daniel Putra Rywandi S. | 13524143 |

---

## Daftar Isi

- [Deskripsi Sistem](#deskripsi-sistem)
- [Cara Menjalankan Sistem](#cara-menjalankan-sistem)
  - [Prasyarat](#prasyarat)
  - [1. Clone repository dan siapkan `.env`](#1-clone-repository-dan-siapkan-env)
  - [2. Jalankan container](#2-jalankan-container)
  - [3. Pasang addon `maison_maintenance`](#3-pasang-addon-maison_maintenance)
  - [4. Login](#4-login)
  - [5. Buka papan pekerjaan maintenance](#5-buka-papan-pekerjaan-maintenance)
  - [6. Lihat data peralatan](#6-lihat-data-peralatan)
  - [7. Buka form pekerjaan](#7-buka-form-pekerjaan)
  - [8. (Admin Sistem) Atur hak akses pengguna](#8-admin-sistem-atur-hak-akses-pengguna)
  - [Perintah lain](#perintah-lain)
  - [Troubleshooting](#troubleshooting)
- [Kredensial Tiap Role](#kredensial-tiap-role)
- [Kesimpulan dan Saran](#kesimpulan-dan-saran)
- [Referensi Teknis](#referensi-teknis)


---

## Deskripsi Sistem

Rawatin adalah sistem informasi pemeliharaan peralatan untuk maison De La Sol. Sistem ini mencatat alur pekerjaan maintenance dari laporan kerusakan, penjadwalan teknisi, inspeksi dan perbaikan, hingga verifikasi dan konfirmasi bahwa peralatan siap dipakai. Setiap pekerjaan melewati tujuh status dengan aturan perpindahan yang dijaga sistem, dan setiap perubahan status tercatat dalam riwayat. 

Sistem Rawatin juga dapat mengelola data peralatan, biaya pemeliharaan beserta bukti dan koreksinya, penanda keterlambatan otomatis, serta kandidat penggantian untuk peralatan yang berulang kali rusak. Hak akses dibedakan per peran. Rawatin dibangun sebagai addon Odoo 17 yang memperluas modul **Maintenance** tanpa mengubah kode inti Odoo.

---

## Cara Menjalankan Sistem

### Prasyarat

- [Docker](https://www.docker.com/) (Docker Desktop di Windows/Mac) dalam keadaan menyala
- Git

### 1. Clone repository dan siapkan `.env`

```bash
git clone https://github.com/aureliajenn/IF3141-Implementasi-K02-G07.git
cd IF3141-Implementasi-K02-G07
cp .env.example .env        # Windows: copy .env.example .env
```

Buka `.env` dan ganti nilai `POSTGRES_PASSWORD`.

**Expected result:** repository ter-clone dan file `.env` berisi `POSTGRES_USER`, `POSTGRES_PASSWORD`, `ODOO_DB_NAME=odoo_app`, dan `ODOO_PORT=8069`.

![Clone repository dan membuat .env](docs/screenshots/00-setup-env.png)

### 2. Jalankan container

```bash
docker compose up -d
```

**Expected result:** dua container berjalan, `db` (PostgreSQL 16) dengan status *healthy* dan `web` (Odoo 17) yang membuka port 8069. Status dapat dicek dengan `docker compose ps`.

![docker compose up dan docker compose ps](docs/screenshots/00-docker-compose-up.png)

Buka http://localhost:8069. Pada start pertama Odoo membuat database `odoo_app` yang masih kosong; tunggu hingga halaman login muncul.

![Halaman login](docs/screenshots/01-halaman-login.jpg)

### 3. Pasang addon `maison_maintenance`

```bash
docker compose run --rm web odoo -d odoo_app -i maison_maintenance --stop-after-init
docker compose restart web
```

**Expected result:** log pemasangan berakhir dengan `Modules loaded.` dan `Registry loaded` tanpa `ERROR`, lalu container `web` dimulai ulang. Pemasangan addon sekaligus memuat data master (tujuh tahapan, tim, kategori peralatan) dan data contoh (akun, vendor, peralatan, pekerjaan, biaya) dari XML.

![Pemasangan addon maison_maintenance](docs/screenshots/00-install-addon.png)

*Screenshot diambil pada database baru bernama `odoo_readme_demo`; pada instalasi pertama gunakan `odoo_app` seperti perintah di atas.*

> Perintah `-i` hanya untuk pemasangan pertama. Jika addon sudah terpasang di database, gunakan perintah **Upgrade modul** (`-u`) pada tabel di bawah. Menjalankan `-i` ulang akan menulis ulang data contoh dan dapat gagal bila status pekerjaan contoh sudah berubah.

### 4. Login

Refresh http://localhost:8069 dan masuk dengan salah satu akun pada bagian [Kredensial](#kredensial-tiap-role), misalnya Koordinator Maintenance.

![Login sebagai Koordinator Maintenance](docs/screenshots/02-login-koordinator.jpg)

**Expected result:** halaman **Ringkasan** tampil dengan jumlah pekerjaan terbuka, kerusakan baru, biaya, ketersediaan peralatan, daftar Perlu Perhatian, Preventif Terdekat, dan Kandidat Penggantian.

![Dashboard Ringkasan](docs/screenshots/03-dashboard-ringkasan.jpg)

### 5. Buka papan pekerjaan maintenance

Pilih menu **Maintenance**.

**Expected result:** papan kanban dengan kolom tujuh status pekerjaan.

![Kanban pekerjaan maintenance](docs/screenshots/04-kanban-pekerjaan.jpg)

### 6. Lihat data peralatan

Pilih menu **Peralatan**, lalu klik salah satu peralatan.

**Expected result:** daftar 14 peralatan contoh, dan halaman detail berisi kondisi terkini, perbaikan terakhir, biaya, ketersediaan, serta tombol **Laporkan Kerusakan**.

![Daftar peralatan](docs/screenshots/05-daftar-peralatan.jpg)

![Detail peralatan](docs/screenshots/06-detail-peralatan.jpg)

### 7. Buka form pekerjaan

Dari papan Maintenance, klik salah satu kartu pekerjaan.

**Expected result:** form pekerjaan dengan bar status di bagian atas dan tab Laporan Kerusakan, Inspeksi dan Perbaikan, Biaya, Koreksi, serta Riwayat Status.

![Form pekerjaan maintenance](docs/screenshots/07-form-pekerjaan.jpg)

### 8. (Admin Sistem) Atur hak akses pengguna

Login sebagai Admin Sistem, buka **Pengaturan → Pengguna**, lalu pilih seorang pengguna.

**Expected result:** tab **Hak Akses** menampilkan bagian *Peran Maison De La Sol* untuk memberi peran pada pengguna.

![Hak akses pengguna](docs/screenshots/08-hak-akses-pengguna.jpg)

### Perintah lain

| Keperluan | Perintah |
|---|---|
| Lihat log | `docker compose logs -f web` |
| Berhenti (data tetap) | `docker compose down` |
| Berhenti dan **menghapus data** | `docker compose down -v` |
| Upgrade modul setelah mengubah model | `docker compose run --rm web odoo -d odoo_app -u maison_maintenance --stop-after-init` |
| Backup database | `./scripts/export_db.sh` (Windows: `scripts\export_db.cmd`) |
| Restore database | `./scripts/import_db.sh` (Windows: `scripts\import_db.cmd`) |

Gunakan `docker compose run --rm web odoo ...`, bukan `exec`, karena hanya `run` yang melewati entrypoint yang memasang koneksi database dari `.env`.

### Troubleshooting

- **Port 8069 terpakai**: ubah `ODOO_PORT` di `.env`, lalu jalankan `docker compose up -d` lagi.
- **`variable is missing a value`**: `.env` belum dibuat atau belum diisi.
- **Modul tidak muncul di Apps**: aktifkan Developer Mode, lalu **Apps → Update Apps List**.
- **Skrip `.sh` error `Permission denied` atau `\r`**: jalankan `chmod +x scripts/*.sh`; di Windows gunakan skrip `.cmd` atau WSL.

---

## Kredensial Tiap Role

Semua akun di bawah dibuat otomatis saat addon dipasang dan memakai password **`Maison2026!`**.

| Role | Login (email) | Hak utama |
|---|---|---|
| Koordinator Maintenance | `koordinator.mt@maisondelasol.test` | Menerima laporan, menjadwalkan, memverifikasi pekerjaan, memeriksa dan mengoreksi biaya |
| Manajer Maintenance | `manajer.mt@maisondelasol.test` | Equipment Manager, memantau eskalasi |
| Teknisi Gedung 1 | `teknisi1@maisondelasol.test` | Mengerjakan inspeksi/perbaikan, mencatat biaya |
| Teknisi Gedung 2 | `teknisi2@maisondelasol.test` | Mengerjakan inspeksi/perbaikan, mencatat biaya |
| Head Bar | `headbar@maisondelasol.test` | Melaporkan kerusakan, konfirmasi kesiapan peralatan |
| Head Chef | `headchef@maisondelasol.test` | Melaporkan kerusakan, konfirmasi kesiapan peralatan |
| Manajer Restoran | `restoran@maisondelasol.test` | Melaporkan kerusakan, hanya melihat laporannya sendiri |
| Manajer Operasional | `operasional@maisondelasol.test` | Melihat semua data, menyetujui pekerjaan berdampak operasional |
| Purchasing | `purchasing@maisondelasol.test` | Mencatat biaya, melihat laporan biaya |
| General Manager | `gm@maisondelasol.test` | Melihat semua data (hanya-baca) |
| Admin Sistem | `admin.sistem@maisondelasol.test` | Mengelola pengguna dan hak akses, menjalankan penjadwal |

Akun superuser bawaan Odoo: `admin` / `admin`.

> Akun dan password di atas hanya untuk lingkungan lokal/demo. Untuk produksi, hapus `data/sample_data.xml` dari `__manifest__.py` dan ganti password `admin`.

---

## Kesimpulan dan Saran

**Kesimpulan.** Rawatin berhasil mengimplementasikan proses pemeliharaan peralatan maison De La Sol di atas Odoo 17, dari laporan kerusakan hingga penutupan pekerjaan yang membutuhkan verifikasi Koordinator dan konfirmasi pengguna peralatan. Aturan status, kewajiban bukti biaya, pencatatan koreksi tanpa menimpa data awal, penanda keterlambatan otomatis, dan kandidat penggantian membuat data maintenance lebih tertib dan dapat ditelusuri, sementara pembagian hak akses per peran memastikan setiap pengguna hanya melihat dan mengubah data yang menjadi tanggung jawabnya.

**Saran.** Pengembangan berikutnya dapat mencakup konfigurasi server email agar pengingat terkirim ke luar Odoo, notifikasi melalui aplikasi pesan yang dipakai staf, akses mobile untuk teknisi di lapangan, serta laporan analitik lanjutan seperti biaya per kategori dan waktu rata-rata perbaikan. Sebelum dipakai di produksi, konfigurasi deployment perlu disiapkan mulai dari `config/odoo.prod.conf.example`, data contoh dihapus, dan backup database dijadwalkan secara rutin.

---

## Referensi Teknis

### Struktur folder

| Path | Isi |
|---|---|
| `custom_addons/maison_maintenance/` | Addon utama sistem |
| `custom_addons/starter_cats/` | Modul contoh dari template IF3141 |
| `config/` | Konfigurasi Odoo development (`odoo.conf`) dan contoh deployment |
| `data/` | CSV data dummy untuk impor manual (opsional); seed utama ada di XML addon |
| `docs/screenshots/` | Screenshot untuk README |
| `scripts/` | Skrip backup/restore database (`.sh` dan `.cmd`) |
| `dump/` | Hasil backup (tidak di-commit) |

### Data awal

- `data/master_data.xml` berisi tujuh tahapan, tim `Engineering & Maintenance`, dan kategori peralatan; `data/sample_data.xml` berisi akun, vendor, peralatan, pekerjaan, dan biaya contoh.
- Keduanya `noupdate="1"`: dimuat sekali saat addon dipasang dan tidak menimpa perubahan manual saat upgrade modul.
- Dump database (`scripts/export_db`) hanya untuk backup pribadi dan tidak di-commit.

### Keamanan: development vs deployment

Konfigurasi di repository ini untuk development lokal: kredensial database dari `.env`, port database tidak dibuka ke host, dan `admin_passwd` tidak diset. Untuk deployment, mulai dari `config/odoo.prod.conf.example` (set `admin_passwd`, `list_db = False`, `proxy_mode`, worker, batas memori) dan jangan memakai `--dev`.
