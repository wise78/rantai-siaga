# Rantai Siaga

**Memastikan peringatan PVMBG benar-benar sampai dan ditindaklanjuti di desa.**

Tim Magma Mia! (Universitas Jenderal Soedirman) · MAGMA API Hackathon 2026

> Rantai Siaga melengkapi MAGMA Indonesia dan **bukan kanal peringatan resmi PVMBG**. Semua informasi kebencanaan
> ditampilkan dengan sumber "MAGMA Indonesia, PVMBG" dan waktu pembaruannya.

- Aplikasi daring: <https://rantai-siaga.eastasia.cloudapp.azure.com>
- Akun juri: dikirim di formulir pengumpulan, tidak ditulis di repositori
- Video demo: (tautan di formulir pengumpulan)

## Masalah yang diselesaikan

Peringatan dini sering berhenti di grup WhatsApp. Pada erupsi Lewotobi (November 2024) PVMBG sudah memperingatkan
pemerintah daerah sejak 1–2 November, tetapi kepala desa tidak menerima pembaruan; satu kepala desa menghapus pesan
PVMBG "karena memori HP penuh". Pada Semeru (Desember 2021) peringatan berhenti di grup WhatsApp pemda, BPBD dan
relawan. UU 24/2007 Pasal 46 menyebut rantai peringatan dini baru selesai saat ada **tindakan oleh masyarakat**,
tetapi belum ada yang mengukur apakah peringatan sampai ke desa, berapa menit, dan apakah sudah ditindaklanjuti.

## Apa yang dilakukan Rantai Siaga

```
MAGMA (status, VAR, VEN, gempa, gerakan tanah, prakiraan bulanan)
   └─► desa terdampak (peta KRB & prakiraan MAGMA, 5 titik sampel per desa)
         └─► kartu tugas per peran (kepala desa, relawan, nakes, takmir) lewat aplikasi, ntfy dan SMS
               └─► balasan 1 diterima · 2 dikerjakan · 3 selesai · 9 butuh bantuan
                     └─► eskalasi otomatis (15/30/60 menit) ─► dashboard BPBD: desa mana yang belum menjawab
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
pengiriman) berbagi satu file SQLite, di belakang Caddy. Rincian desain: `docs/superpowers/specs/`.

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
Mode rekaman memakai respons MAGMA asli yang tersimpan di `data/fixtures/` dan selalu berlabel "bukan status terkini".

Mode langsung (server): salin `.env.example` menjadi `.env`, isi kredensial dan rahasia (jangan di-commit), lalu ikuti
`deploy/setup_vps.sh` (Ubuntu 24.04, Caddy, systemd).

```bash
uv sync && uv run rantai-init && uv run rantai-seed   # database, desa, akun, kontak simulasi
uv run rantai-api                                     # API di 127.0.0.1:8000
uv run rantai-worker                                  # polling MAGMA, eskalasi, pengiriman
cd frontend && npm ci && npm run build                # PWA statis di frontend/dist
```

Tes: `uv run pytest`, `cd frontend && npx vitest run && npx playwright test`.

## Keterbatasan

- Kontak di instance demo adalah **kontak simulasi**, kecuali petugas yang didaftarkan admin. Kejadian nyata tidak mengirim
  pesan kepada siapa pun (mode demo); petugas terdaftar menerima kartu dan push saat latihan (Gladi).
- Panduan tindakan lokal disusun dari dokumen publik; BPBD perlu meninjau kata-katanya sebelum dipakai sungguhan.
- Batas desa disederhanakan (cahyadsn, MIT); zona per desa diambil dari 5 titik sampel, bukan seluruh poligon.
- Gerbang SMS sungguhan: endpoint `/api/sms-gateway/*` sudah tersedia, tetapi skrip untuk HP Android belum dibuat; demo memakai simulator SMS dengan parser yang sama.

## Hak dan lisensi

Hak ekonomi atas aplikasi ini dialihkan kepada PVMBG sesuai Peraturan MAGMA API Hackathon 2026 Bagian 9 (lihat
[`NOTICE`](NOTICE)). Data MAGMA tetap milik MAGMA Indonesia, PVMBG. Pengungkapan penggunaan asisten AI:
[`docs/AI_DISCLOSURE.md`](docs/AI_DISCLOSURE.md).
