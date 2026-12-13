# Pengungkapan penggunaan asisten AI

Sesuai Ketentuan Teknis Bagian 9, tim mencantumkan asisten AI yang dipakai dan kegunaannya.

| Asisten | Dipakai untuk |
|---|---|
| Claude (Anthropic), melalui Claude Code | Riset latar belakang dan pembanding; menyusun dokumen desain dan rencana kerja; menulis kode backend dan frontend bersama ketua tim dengan metode test-driven (tes ditulis sebelum kode); menulis tes; meninjau keamanan dan aksesibilitas; menyusun dokumentasi ini, buku panduan PDF dan README; membuat skrip pembangun video penjelasan dan banner |
| ElevenLabs (paket gratis, suara "Sarah") | Hanya untuk **narasi suara video penjelasan**. Teks narasi ditulis oleh tim; tidak ada suara atau teks AI di dalam aplikasi |
| HyperFrames | Alat penyusun video (HTML menjadi video) untuk materi demonstrasi; bukan bagian dari aplikasi |

Pernyataan tim:

- Asisten AI hanya dipakai sebagai alat bantu pengembangan. **Tidak ada model AI di jalur peringatan**: penentuan desa,
  kartu tugas, SMS dan eskalasi dijalankan oleh aturan yang deterministik dan teruji, sehingga tidak ada risiko
  teks rekaan atau penafsiran ulang status.
- Tim bertanggung jawab penuh atas seluruh kode yang diserahkan, termasuk bagian yang dibantu AI: kebenaran
  (216 tes backend, 47 tes komponen dan unit, 6 berkas skenario end-to-end), keamanan (lihat `docs/SECURITY.md`) dan kepatuhan lisensi
  (lihat `docs/COMPONENTS.md`).
- Tim mampu menjelaskan setiap bagian kode; peta modul ada di `docs/DEMO.md` bagian "Peta kode".
