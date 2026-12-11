import { SiteHeader } from '../components/Brand'

export function About() {
  return (
    <div className="min-h-screen">
      <SiteHeader />
      <main className="mx-auto max-w-3xl px-5 pb-16">
        <div className="flex items-center gap-4 py-8">
          <img src="/mascot.svg" alt="Si Kentong, maskot Rantai Siaga" width={64} height={77} data-mascot />
          <h1 className="text-3xl font-extrabold">Tentang Rantai Siaga</h1>
        </div>
        <div className="space-y-6 leading-relaxed">
          <p>
            Rantai Siaga mengambil data resmi dari API MAGMA Indonesia (PVMBG): status gunung api, laporan aktivitas,
            informasi letusan, tanggapan gerakan tanah, analisis gempa bumi, peta kawasan rawan bencana dan prakiraan
            gerakan tanah bulanan. Dari data itu, aplikasi menentukan desa yang perlu bertindak, mengirim kartu tugas per
            peran, dan mencatat konfirmasi.
          </p>
          <section>
            <h2 className="text-xl font-bold">Yang tidak dilakukan aplikasi ini</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li>Tidak mengubah, menafsirkan ulang, atau memprakirakan status gunung api.</li>
              <li>Tidak menggantikan kanal peringatan resmi PVMBG, BPBD maupun BMKG.</li>
              <li>Tidak memakai logo PVMBG, Badan Geologi atau Kementerian ESDM.</li>
            </ul>
          </section>
          <section>
            <h2 className="text-xl font-bold">Sumber data</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li>MAGMA Indonesia, PVMBG: status, laporan, peta KRB dan prakiraan (via API resmi).</li>
              <li>Batas desa: cahyadsn/wilayah_boundaries dan cahyadsn/wilayah (lisensi MIT).</li>
              <li>Peta dasar: © kontributor OpenStreetMap (ODbL).</li>
              <li>Panduan tindakan lokal: Renkon Merapi Sleman 2020, DIY 2019, Jawa Tengah 2020–2023, Kepmendesa 71/2021.</li>
            </ul>
          </section>
          <p className="text-sm text-muted">
            Hak ekonomi atas aplikasi ini dialihkan kepada PVMBG sesuai peraturan MAGMA API Hackathon 2026. Daftar komponen
            dan lisensi ada di repositori (docs/COMPONENTS.md).
          </p>
        </div>
      </main>
    </div>
  )
}
