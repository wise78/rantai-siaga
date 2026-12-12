# Demo, uji coba dan peta kode

## Skenario video (2–3 menit)

1. **0:00–0:20 Masalah.** Lewotobi 2024 (kepala desa menghapus pesan PVMBG), Semeru 2021 (peringatan berhenti di
   grup WhatsApp). "Peringatan terkirim belum tentu sampai, dan belum tentu ditindaklanjuti."
2. **0:20–0:40 Data resmi.** Halaman publik: status Merapi dan Slamet dari MAGMA lengkap dengan sumber, waktu dan
   keterangan bukan kanal resmi; peta zona KRB dan prakiraan; data terbaru MAGMA (gempa, gerakan tanah, VEN); skala
   tingkat aktivitas; prakiraan gerakan tanah Banyumas bulan ini (147 desa Tinggi).
   Lalu sebagai warga di HP: **Cek desa Anda** → ketik "Kepuharjo" → KRB III Merapi, status resmi, rekomendasi asli,
   desa bersaudara. Satu tautan `/?desa=…` bisa dibagikan ke grup warga.
3. **0:40–1:20 Gladi Merapi.** BPBD memulai latihan; 126 desa di KRB Merapi menyala kuning. Di HP (bingkai perangkat),
   relawan desa menerima kartu: status resmi, rekomendasi PVMBG teks asli, panduan lokal. Tekan "Diterima" → desa
   berubah hijau di dashboard secara langsung.
4. **1:20–1:50 SMS dan eskalasi.** Simulator SMS: SMS ke desa tanpa internet, balas "1". Desa lain tidak menjawab →
   kirim ulang ke sekdes → "Telepon sekarang" dengan nomor camat. Petugas BPBD mencatat hasil telepon
   (Tersambung / Tidak diangkat / Nomor salah); "Tersambung" menutup rantai desa itu. Desa bersaudara menerima
   "siapkan penerimaan pengungsi".
5. **1:50–2:15 Banyumas.** Gladi hujan lebat: peringatan BMKG nyata (Kec. Cilongok) + prakiraan MAGMA → kartu "ronda
   lereng". Satu desa membalas "9" → masuk antrean "Butuh bantuan".
6. **2:15–2:40 Metrik dan laporan.** Ringkasan status desa (bisa disaring), median waktu konfirmasi, laporan pasca-kejadian
   yang dibuka dengan grafik konfirmasi terhadap batas T1/T2/T3, rincian per zona, desa yang belum menjawab dikelompokkan
   per kecamatan, dan bisa dicetak. "Untuk pertama kalinya keterlambatan di tingkat desa terukur."
7. **2:40–3:00 Andal dan patuh.** HTTPS, open source, pemindaian keamanan bersih, bukan kanal resmi PVMBG.

Rekam dengan Playwright (`video: "on"`) di URL daring; gunakan bingkai perangkat untuk tampilan HP.

## Uji teman

Kirim URL daring dan akun `juri` (dari formulir pengumpulan). Setiap butir dicentang oleh minimal satu teman.

- [ ] Halaman publik terbuka di HP; status gunung api memuat sumber, waktu dan "bukan kanal peringatan resmi PVMBG"
- [ ] Masuk BPBD dengan akun juri berhasil; dashboard dan peta tampil
- [ ] Mulai "Gladi: Gunung Merapi"; banner SIMULASI / LATIHAN tampil
- [ ] Tab "Petugas desa" → "Buka sebagai Relawan" → tekan "Diterima" → desa menjadi hijau di dashboard (≤ 3 detik)
- [ ] Tab "Simulator SMS" → balas "9" → desa muncul di "Butuh bantuan"
- [ ] Tunggu ±1 menit tanpa menjawab desa lain → eskalasi dan "Telepon sekarang" muncul; catat hasil telepon, "Tersambung" membuat desa hijau
- [ ] Buka dashboard dari tab/perangkat lain → muncul tombol "Pantau Gladi" untuk latihan yang sedang berjalan
- [ ] Buka "Laporan" sebuah kejadian → laporan bisa dicetak
- [ ] Buka kartu sebagai Takmir → naskah pengumuman pengeras suara tampil
- [ ] Aktifkan mode pesawat di HP petugas → kartu tetap terlihat dengan label "Tersimpan offline"

## Peta kode (untuk sesi penjelasan)

| Bagian | Berkas | Isi |
|---|---|---|
| Klien MAGMA | `backend/app/magma/client.py` | Login sekali per 61 menit, batas 50/menit dan 4.000/hari, Retry-After, snapshot, redaksi rahasia |
| Parser | `backend/app/magma/parsers.py`, `channels/bmkg.py` | Data MAGMA/BMKG menjadi objek; teks resmi tidak diubah |
| Worker | `backend/app/worker/runner.py`, `jobs.py` | Jadwal tersimpan di database, tahan restart; satu pekerjaan gagal tidak menghentikan yang lain |
| Kejadian | `backend/app/domain/ingest.py` | Kejadian idempoten, cek konsistensi status vs VAR |
| Penargetan | `backend/app/domain/targeting.py` | Aturan siapa menerima kartu (KRB, prakiraan, BMKG, desa bersaudara) |
| Pengiriman | `backend/app/domain/delivery.py`, `channels/sms.py`, `channels/ntfy.py` | Kartu per peran, mesin status 1/2/3/9, SMS, push |
| Eskalasi | `backend/app/domain/escalation.py` | T1/T2/T3 per desa, tersimpan di database |
| Gladi | `backend/app/domain/gladi.py` | Memutar ulang catatan asli dengan label latihan, terisolasi per sesi |
| API | `backend/app/api/*` | Autentikasi, CSRF, batas laju, SSE, rute BPBD/petugas/SMS/Gladi |
| Frontend | `frontend/src/routes/*`, `components/*` | Halaman publik, PWA petugas, dashboard BPBD, simulator SMS, laporan, TOA |
| Data | `data/` | Desa, profil bahaya MAGMA, kartu, skenario, fixture rekaman |
