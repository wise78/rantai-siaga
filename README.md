<p align="center">
  <img src="assets/banner.png" alt="Rantai Siaga: memastikan peringatan PVMBG benar-benar sampai dan ditindaklanjuti di desa" width="100%">
</p>

# Rantai Siaga

**Memastikan peringatan PVMBG benar-benar sampai dan ditindaklanjuti di desa.**

Tim **Magma Mia!** (Universitas Jenderal Soedirman) · MAGMA API Hackathon 2026

> Rantai Siaga melengkapi MAGMA Indonesia dan **bukan kanal peringatan resmi PVMBG**. Semua informasi kebencanaan
> ditampilkan dengan sumber "MAGMA Indonesia, PVMBG" dan waktu pembaruannya.

## Ringkasan

MAGMA sudah menerbitkan status dan rekomendasi gunung api dengan cepat. Yang belum terukur adalah **rantai terakhirnya**:
apakah peringatan itu sampai ke kepala desa, takmir, relawan dan tenaga kesehatan, berapa menit, dan apakah mereka
sudah bertindak. Rantai Siaga mengubah data resmi MAGMA menjadi **kartu tugas per peran di tiap desa**, meminta
**konfirmasi dua arah** (aplikasi, notifikasi push, atau balasan SMS), **mengeskalasi otomatis** bila desa tidak
menjawab, dan menampilkan **dashboard BPBD langsung**: desa mana yang sudah menjawab, berapa lama, dan desa mana yang
harus ditelepon sekarang. Aplikasi tidak pernah mengubah, memprakirakan atau menafsirkan ulang status resmi PVMBG;
rekomendasi selalu tampil dalam teks aslinya.

## Mulai di sini (untuk juri)

| | |
|---|---|
| **Aplikasi daring** | <https://rantai-siaga.eastasia.cloudapp.azure.com> |
| **Akun juri** | nama pengguna `juri`; kata sandi ada di formulir pengumpulan (tidak ditulis di repositori) |
| **Video penjelasan** (3 mnt 53 dtk) | [Unduh MP4, 24 MB](https://github.com/wise78/rantai-siaga/releases/download/v1.0.0/rantai-siaga-penjelasan.mp4); salinan di repositori: [`docs/demo/rantai-siaga-penjelasan.mp4`](docs/demo/rantai-siaga-penjelasan.mp4) |
| **Buku panduan lengkap** (PDF, 69 halaman) | [`docs/Panduan_Lengkap_Rantai_Siaga.pdf`](docs/Panduan_Lengkap_Rantai_Siaga.pdf): cara pakai tiap peran, 46 tangkapan layar, teknologi, keamanan |
| **Tutorial interaktif** | tombol **Mulai latihan** (Gladi) di dashboard BPBD: memutar ulang catatan MAGMA/BMKG yang nyata, berlabel SIMULASI |

[![Video penjelasan Rantai Siaga](docs/img/video-poster.jpg)](https://github.com/wise78/rantai-siaga/releases/download/v1.0.0/rantai-siaga-penjelasan.mp4)

### Coba dalam 3 menit

1. Buka aplikasi. Di halaman publik ada status Merapi dan Slamet dari MAGMA (dengan sumber dan waktu). Ketik
   **"Kepuharjo"** di *Cek desa Anda*: muncul zona KRB, status resmi, rekomendasi asli dan desa bersaudara.
2. **Masuk BPBD** dengan akun juri, lalu klik **Mulai latihan** → *Gladi: Gunung Merapi*. 126 desa menyala kuning.
3. Tab **Petugas desa** → *Buka sebagai Relawan* → tekan **Diterima**: desa berubah hijau di dashboard dalam hitungan detik.
4. Tab **Simulator SMS** → balas **9**: desa masuk daftar *Butuh bantuan*.
5. Tunggu sekitar satu menit: desa yang tidak menjawab dieskalasi dan muncul di panel **Telepon sekarang**. Catat hasil
   telepon; *Tersambung* menutup rantai desa itu. Buka **Laporan** untuk rantai waktu pasca-kejadian yang bisa dicetak.

Latihan memakai **kontak simulasi**: tidak ada SMS atau pesan nyata yang terkirim kepada siapa pun.

## Di mana setiap materi penyerahan

| Materi (Peraturan Bagian 6) | Lokasi |
|---|---|
| 1. Kode sumber, semua berkas untuk menjalankan, membangun dan mengembangkan | repositori ini: [`backend/`](backend), [`frontend/`](frontend), [`data/`](data), [`deploy/`](deploy), [`scripts/`](scripts); konfigurasi contoh [`.env.example`](.env.example) |
| 2. Aplikasi yang dapat dijalankan | daring di URL di atas; lokal lewat [Menjalankan secara lokal](#menjalankan-secara-lokal-mode-rekaman-tanpa-kredensial) |
| 3. Dokumentasi singkat (nama, masalah, fitur, cara kerja, pemanfaatan API MAGMA, teknologi, instalasi) | halaman ini; versi lengkap: [buku panduan PDF](docs/Panduan_Lengkap_Rantai_Siaga.pdf) |
| 4. Materi demonstrasi | [video penjelasan](docs/demo/rantai-siaga-penjelasan.mp4) (juga di [rilis v1.0.0](https://github.com/wise78/rantai-siaga/releases/tag/v1.0.0)), buku panduan PDF, dan Gladi interaktif di aplikasi; skenario dan peta kode: [`docs/DEMO.md`](docs/DEMO.md) |
| 5. Komponen dan dependensi (nama, versi, sumber, lisensi) | [`docs/COMPONENTS.md`](docs/COMPONENTS.md) |
| Keamanan dan pemindaian kerentanan dependensi (Bagian 7) | [`docs/SECURITY.md`](docs/SECURITY.md) |
| Pengungkapan penggunaan asisten AI (Bagian 9) | [`docs/AI_DISCLOSURE.md`](docs/AI_DISCLOSURE.md) |
| Desain dan rencana kerja | [`docs/superpowers/specs/`](docs/superpowers/specs), [`docs/superpowers/plans/`](docs/superpowers/plans) |
| Hak dan atribusi | [`NOTICE`](NOTICE) |

## Masalah yang diselesaikan

Peringatan dini sering berhenti di grup WhatsApp. Pada erupsi Lewotobi (November 2024) PVMBG sudah memperingatkan
pemerintah daerah sejak 1–2 November, tetapi kepala desa tidak menerima pembaruan; satu kepala desa menghapus pesan
PVMBG "karena memori HP penuh". Pada Semeru (Desember 2021) peringatan berhenti di grup WhatsApp pemda, BPBD dan
relawan. UU 24/2007 Pasal 46 menyebut rantai peringatan dini baru selesai saat ada **tindakan oleh masyarakat**,
tetapi belum ada yang mengukur apakah peringatan sampai ke desa, berapa menit, dan apakah sudah ditindaklanjuti.

## Cara kerja

```mermaid
flowchart LR
  M["MAGMA API<br/>status, VAR, VEN, gempa,<br/>gerakan tanah"] --> W["Worker<br/>polling dan cek konsistensi"]
  G["MAGMA WMS<br/>KRB dan prakiraan bulanan"] --> P["Profil bahaya<br/>684 desa"]
  W --> T["Penargetan<br/>desa dan peran"]
  P --> T
  T --> K["Kartu tugas per peran"]
  K --> A["Aplikasi petugas (PWA)"]
  K --> N["Notifikasi ntfy"]
  K --> S["SMS"]
  A --> C["Konfirmasi<br/>1 diterima, 2 dikerjakan,<br/>3 selesai, 9 butuh bantuan"]
  N --> C
  S --> C
  C --> D["Dashboard BPBD langsung (SSE)"]
  T -.->|tanpa konfirmasi| E["Eskalasi<br/>15, 30, 60 menit"]
  E --> D
```

Fitur utama:

1. **Profil bahaya per desa dari data resmi**: layanan Geohazard Location Awareness MAGMA di 5 titik sampel per desa
   (zona KRB tertinggi, kerentanan gerakan tanah, kelas KRB gempa) dan **prakiraan gerakan tanah bulanan** dari peta
   WMS MAGMA. 684 desa: kawasan Merapi (≤ 20 km) dan seluruh Kabupaten Banyumas.
2. **Kartu tugas per peran**: rekomendasi resmi PVMBG ditampilkan **apa adanya**, lalu panduan tindakan lokal yang
   disusun dari dokumen Renkon/Kepmendesa (berlabel jelas bukan rekomendasi PVMBG). 56 kartu, sumber di
   `data/cards/SUMBER.md`.
3. **Konfirmasi dua arah**: tombol di aplikasi petugas (PWA, bisa offline), tombol "Diterima" langsung dari notifikasi
   ntfy, atau balasan SMS. Simulator SMS menampilkan SMS persis seperti yang diterima desa tanpa internet.
4. **Eskalasi**: tanpa konfirmasi 15 menit → kirim ulang + sekdes; 30 menit → camat + daftar "Telepon sekarang";
   60 menit → desa ditandai tidak terjangkau.
5. **Dashboard BPBD langsung (SSE)**: peta desa berwarna menurut status, persentase desa yang menerima, median waktu
   konfirmasi, antrean telepon dan permintaan bantuan, lapisan peta MAGMA (KRB, prakiraan, kerentanan).
6. **Desa bersaudara**: saat desa KRB III terpicu, desa penyangganya otomatis mendapat kartu "siapkan penerimaan
   pengungsi" (37 pasangan dari daftar BPBD Kab. Magelang).
7. **Peringatan hujan lebat BMKG** (sumber pendukung) digabung dengan prakiraan MAGMA untuk desa rawan longsor di
   Banyumas: kartu "ronda lereng, siapkan evakuasi".
8. **Gladi (latihan)**: memutar ulang catatan MAGMA/BMKG yang nyata, tanpa diubah, berlabel "SIMULASI / LATIHAN",
   dengan waktu dipercepat 30×. Setiap sesi latihan terpisah, jadi beberapa juri bisa mencoba bersamaan.
9. **Naskah pengumuman TOA** untuk takmir dan **laporan pasca-kejadian** yang bisa dicetak (rantai waktu dari terbit di
   MAGMA sampai konfirmasi tiap desa).
10. **Cek desa Anda (untuk warga)**: warga mengetik nama desa atau memakai lokasinya, lalu melihat zona KRB dari peta
    MAGMA, status resmi gunung api beserta rekomendasi aslinya, zona prakiraan gerakan tanah bulan ini, dan desa
    bersaudaranya. Tautan `/?desa=<kode>` bisa dibagikan lewat WhatsApp atau SMS. Aplikasi tidak pernah menyatakan
    sebuah desa "aman"; lokasi tidak disimpan.

## Tampilan

Tangkapan layar dari mode rekaman (data MAGMA yang direkam, kontak simulasi). Seluruh layar dijelaskan satu per satu di
[buku panduan](docs/Panduan_Lengkap_Rantai_Siaga.pdf).

| | |
|---|---|
| ![Halaman publik](docs/img/pub-home.jpg) | ![Dashboard BPBD saat latihan dimulai](docs/img/bpbd-gladi-awal.jpg) |
| **Halaman publik**: status resmi MAGMA beserta sumber, waktu dan rekomendasi asli, serta *Cek desa Anda*. | **Dashboard BPBD**: 126 desa Merapi menunggu jawaban; angka konfirmasi, median waktu, desa dieskalasi dan permintaan bantuan. |
| ![Eskalasi dan telepon](docs/img/bpbd-eskalasi.jpg) | ![Kartu tugas di HP petugas](docs/img/ph-kartu-atas.jpg) |
| **Eskalasi**: desa hijau sudah menjawab, merah belum; panel *Telepon sekarang* dengan nomor tersamarkan dan pencatatan hasil. | **Kartu tugas di HP kepala desa**: status resmi, rekomendasi PVMBG (teks asli) dan panduan tindakan lokal untuk perannya. |

## Pemanfaatan API MAGMA

| Data | Endpoint | Interval | Untuk |
|---|---|---|---|
| Tingkat aktivitas + tanggal laporan terakhir | `GET /api/v2/volcano/list/status-date` | 5 menit | Sumber status resmi (teks persis) dan pemicu perubahan level |
| Laporan aktivitas (VAR) | `GET /api/v2/volcano/var/{MER,SLA}` | 15 menit | Rekomendasi resmi + pengecekan konsistensi |
| Letusan (VEN) | `GET /api/public/cap/feed` → `GET /api/v2/volcano/ven/{id}` | 60 detik (feed publik) | Pemicu erupsi tanpa memakai kuota |
| Gempa bumi | `GET /api/v2/earthquake-tsunami/latest` | 10 menit | Kartu pemeriksaan bangunan (M ≥ 5, ≤ 100 km) |
| Gerakan tanah | `GET /api/v2/ground-movement` | 10 menit | Kartu tindak lanjut di lokasi dan desa sekitarnya |
| Rekomendasi teknis | `GET /api/v2/geohazard-dashboard/rektek` | 30 menit | Panel informasi |
| Daftar gunung api | `GET /api/v2/volcano/list` | 24 jam | Kode, nama, koordinat |
| Profil bahaya titik | `GET /api/public/geohazard/my-location` | sekali per desa | Zona KRB, kerentanan, KRB gempa |
| Prakiraan gerakan tanah | WMS `GetFeatureInfo` `pmbgi:prakiraan_{tahun}_{bulan}` | sekali per bulan | Kartu kesiapsiagaan bulanan |
| Peta | WMS `GetMap` `pmbgi:KRB_GA_2023_KSP`, `prakiraan`, `zkgt_indonesia`, `ga_rek` | dari peta | Lapisan peta dashboard |

Kepatuhan: semua panggilan dari server; token disimpan di server dan dipakai ulang; login dibatasi sekali per 61 menit
(tercatat di database, tetap berlaku walau proses restart); batas lokal 50 permintaan/menit dan 4.000/hari; `Retry-After`
dipatuhi; tidak ada polling di bawah 60 detik; setiap respons disimpan dengan waktu ambil. Perkiraan pemakaian ±800
permintaan `/api/v2` per hari (16% kuota).

## Kepatuhan aturan informasi (Ketentuan Teknis §8)

- Setiap tampilan, SMS, notifikasi dan naskah TOA memuat "Sumber: MAGMA Indonesia, PVMBG", waktu terbit/ambil, dan
  "bukan kanal peringatan resmi PVMBG" (BMKG diberi atribusi sendiri).
- Status ditampilkan **persis** dari `status-date`; aturan penargetan hanya memilih penerima, tidak pernah mengubah atau
  memprakirakan status. Jika VAR dan status-date berbeda, ditampilkan "Data sedang diperbarui, rujuk magma.esdm.go.id".
- Data lama diberi label **KEDALUWARSA** (status 30 menit, VAR 7/26 jam, kejadian 24 jam). Mode rekaman (replay) selalu
  diberi banner "bukan status terkini". Setelah kredensial berakhir, status terakhir tetap tampil dengan label
  kedaluwarsa.
- Rekomendasi PVMBG selalu ditampilkan dalam teks asli. Tidak ada logo PVMBG, Badan Geologi atau ESDM.

## Teknologi

Python 3.12 · FastAPI · SQLModel/SQLite (WAL) · httpx · Shapely · argon2 · PyJWT · defusedxml ·
React 19 + Vite + TypeScript · Tailwind CSS · Leaflet + OpenStreetMap · Lucide · vite-plugin-pwa ·
ntfy (push, self-hosted) · Caddy (HTTPS) · systemd. Pengujian: pytest, Vitest, Playwright (e2e).
Daftar lengkap komponen, versi dan lisensi: [`docs/COMPONENTS.md`](docs/COMPONENTS.md). Keamanan dan hasil pemindaian
dependensi: [`docs/SECURITY.md`](docs/SECURITY.md).

Arsitektur: dua proses Python (`rantai-api` untuk HTTP/SSE, `rantai-worker` untuk polling MAGMA, eskalasi dan
pengiriman) berbagi satu file SQLite, di belakang Caddy. Rincian desain: `docs/superpowers/specs/`. Peta modul kode:
[`docs/DEMO.md`](docs/DEMO.md#peta-kode-untuk-sesi-penjelasan).

## Keberlanjutan dan pengembangan

- **Biaya rendah**: satu VM kecil (2 vCPU, ±1 GB RAM) menjalankan semuanya; seluruh komponen open source, tanpa layanan
  berbayar. Notifikasi lewat ntfy yang dipasang sendiri; kuota MAGMA terpakai ±16% per hari.
- **Wilayah baru dengan sedikit kerja**: tambah batas desa (`scripts/prepare_desa.py --kab`), ambil profil bahaya
  dari MAGMA (`scripts/profile_desa.py`), dan isi daftar desa bersaudara. Gunung api yang dipantau diatur lewat
  `WATCHED_VOLCANOES` di `.env`; gunung baru cukup ditambah satu baris pemetaan kode ke nama lapisan KRB.
- **Siap dipakai BPBD**: kartu tugas disusun dari Renkon/SOP dan bisa ditinjau BPBD (`data/cards/`). Gladi memakai
  data MAGMA asli, sehingga latihan rutin desa bisa diukur (persentase desa menjawab, waktu konfirmasi) dan dicetak.
- **Pendaftaran petugas**: admin BPBD mendaftarkan petugas di `/bpbd/petugas` (desa, peran, nama, nomor HP). Tiap orang
  mendapat tautan pribadi (tampil sekali, bisa diganti atau dicabut) dan topik push ntfy rahasia; tanpa akun atau kata sandi.
- **Pekerjaan berikutnya**: impor kontak massal (CSV) dan aktivasi lewat balasan SMS, aplikasi gerbang SMS di HP
  Android (endpoint `/api/sms-gateway/*` sudah ada), dan uji lapangan bersama satu desa dan BPBD.

## Menjalankan secara lokal (mode rekaman, tanpa kredensial)

Prasyarat: [uv](https://docs.astral.sh/uv/), Node.js 20+.

```bash
# Windows
powershell -ExecutionPolicy Bypass -File scripts/run_local.ps1
# Linux / macOS
bash scripts/run_local.sh
```

Buka `http://localhost:5173`, masuk BPBD dengan `juri` / kata sandi yang dicetak skrip, lalu klik **Mulai latihan**.
Mode rekaman memakai respons MAGMA asli yang direkam pada 11 Desember 2026 (`data/fixtures/`) dan selalu berlabel
"bukan status terkini".

Mode langsung (server): salin `.env.example` menjadi `.env`, isi kredensial dan rahasia (jangan di-commit), lalu ikuti
`deploy/setup_vps.sh` (Ubuntu 24.04, Caddy, systemd).

```bash
uv sync && uv run rantai-init && uv run rantai-seed   # database, desa, akun, kontak simulasi
uv run rantai-api                                     # API di 127.0.0.1:8000
uv run rantai-worker                                  # polling MAGMA, eskalasi, pengiriman
cd frontend && npm ci && npm run build                # PWA statis di frontend/dist
```

## Pengujian

| Lapisan | Perintah | Hasil (13 Des 2026) |
|---|---|---|
| Backend (pytest) | `uv run pytest` | 216 lulus |
| Frontend (Vitest) | `cd frontend && npx vitest run` | 47 lulus (12 berkas) |
| End-to-end (Playwright) | `cd frontend && npx playwright test` | 6 berkas skenario |
| Kerentanan dependensi | `pip-audit`, `npm audit --omit=dev` | tidak ada temuan; rincian di [`docs/SECURITY.md`](docs/SECURITY.md) |

## Keterbatasan

- Kontak di instance demo adalah **kontak simulasi**, kecuali petugas yang didaftarkan admin. Kejadian nyata tidak mengirim
  pesan kepada siapa pun (mode demo); petugas terdaftar menerima kartu dan push saat latihan (Gladi).
- Panduan tindakan lokal disusun dari dokumen publik; BPBD perlu meninjau kata-katanya sebelum dipakai sungguhan.
- Batas desa disederhanakan (cahyadsn, MIT); zona per desa diambil dari 5 titik sampel, bukan seluruh poligon.
- Gerbang SMS sungguhan: endpoint `/api/sms-gateway/*` sudah tersedia, tetapi skrip untuk HP Android belum dibuat; demo memakai simulator SMS dengan parser yang sama.
- Dokumentasi API resmi dari panitia tidak disertakan di repositori ini. Berkas `data/fixtures/` hanya berisi respons yang
  direkam langsung dari API.

## Hak, lisensi dan atribusi

Hak ekonomi atas aplikasi ini dialihkan kepada PVMBG sesuai Peraturan MAGMA API Hackathon 2026 Bagian 9 (lihat
[`NOTICE`](NOTICE)). Data MAGMA tetap milik MAGMA Indonesia, PVMBG. Pengungkapan penggunaan asisten AI:
[`docs/AI_DISCLOSURE.md`](docs/AI_DISCLOSURE.md).

Video penjelasan: narasi suara oleh ElevenLabs (paket gratis, suara "Sarah"); musik latar adalah komposisi orisinal tim
yang dibuat dengan kode; efek suara dari Pixabay/CC0; animasi dibuat dengan HyperFrames. Cuplikan layar aplikasi di
dalamnya direkam dari aplikasi ini dalam mode rekaman. Alat-alat ini hanya dipakai untuk materi demonstrasi, bukan
komponen aplikasi yang berjalan.
