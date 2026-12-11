"""Generate data/cards/*.yaml from one reviewed table (keeps 52 cards consistent). Run once after edits."""

from pathlib import Path

import yaml

OUT = Path(__file__).resolve().parents[1] / "data" / "cards"
S_SLEMAN = "Renkon Erupsi Merapi Kab. Sleman 2020: prosedur per tingkat aktivitas"
S_JATENG = "Renkon Erupsi Merapi Prov. Jawa Tengah 2020-2023: klaster evakuasi dan komunikasi"
S_DIY = "Renkon Merapi Prov. DIY 2019: pengungsian dan logistik"
S_DESA = "Kepmendesa 71/2021: peringatan dini, jalur dan titik kumpul evakuasi desa"
S_BERSAUDARA = "Program Desa Bersaudara (Paseso) Kab. Magelang"
S_GT = "Peringatan dini gerakan tanah bulanan PVMBG (saran baku: ronda saat hujan > 2 jam)"

# (level, zone, role): (judul, [aksi], sms, sumber)
V = {}
def add(level, zone, role, judul, aksi, sms, sumber):
    V[(level, zone, role)] = (judul, aksi, sms, sumber)

# Level II (Waspada)
add(2, "KRB3", "KADES", "Waspada: siapkan desa", ["Aktifkan posko dan grup komunikasi siaga desa", "Perbarui data warga rentan: lansia, difabel, ibu hamil, balita", "Pastikan jalur evakuasi dan titik kumpul bebas hambatan", "Larang warga dan pendaki masuk area bahaya sesuai rekomendasi resmi"], "Aktifkan posko, data warga rentan, cek jalur evakuasi", f"{S_DESA}; {S_SLEMAN}")
add(2, "KRB3", "RELAWAN", "Waspada: cek jalur dan alat", ["Cek jalur evakuasi dan titik kumpul bersama warga", "Siapkan HT/radio dan jadwal piket pemantauan", "Data warga rentan dan ternak yang perlu dibantu saat evakuasi", "Sampaikan rekomendasi resmi kepada warga"], "Cek jalur evakuasi, siapkan HT, data warga rentan", f"{S_JATENG}; {S_DESA}")
add(2, "KRB3", "NAKES", "Waspada: siaga kesehatan", ["Data warga rentan dan kebutuhan obat rutinnya", "Siapkan masker dan perlengkapan P3K", "Koordinasi siaga dengan puskesmas"], "Data warga rentan, siapkan masker dan P3K", S_DESA)
add(2, "KRB3", "TAKMIR", "Waspada: pengumuman", ["Umumkan status resmi lewat pengeras suara, ajak warga tenang", "Sampaikan hanya informasi resmi, jangan sebar kabar belum jelas", "Siapkan masjid sebagai tempat pengumuman darurat"], "Umumkan status resmi, ajak warga tenang", S_DESA)
add(2, "KRB2_1", "KADES", "Waspada: informasikan warga", ["Sampaikan status resmi kepada warga", "Perbarui data warga rentan", "Cek jalur evakuasi dan titik kumpul"], "Sampaikan status resmi, perbarui data warga rentan", S_DESA)
add(2, "KRB2_1", "RELAWAN", "Waspada: pantau", ["Pantau informasi resmi dan grup siaga desa", "Cek jalur evakuasi dan titik kumpul", "Siapkan masker untuk kemungkinan hujan abu"], "Pantau info resmi, cek jalur evakuasi, siapkan masker", f"{S_DESA}; {S_JATENG}")
add(2, "KRB2_1", "NAKES", "Waspada: siaga kesehatan", ["Siapkan masker dan obat gangguan pernapasan", "Data warga rentan", "Koordinasi siaga dengan puskesmas"], "Siapkan masker dan obat ISPA, data warga rentan", S_DESA)
add(2, "KRB2_1", "TAKMIR", "Waspada: pengumuman", ["Umumkan status resmi dan ajak warga tenang", "Imbau warga hanya percaya informasi resmi", "Imbau warga menyiapkan masker"], "Umumkan status resmi, imbau siapkan masker", S_DESA)
add(2, "PENERIMA", "KADES", "Desa bersaudara: cek kesiapan", ["Cek kesiapan tempat pengungsian desa", "Koordinasi dengan kepala desa asal (desa bersaudara)", "Data kapasitas tempat dan kebutuhan dasar"], "Cek tempat pengungsian, koordinasi desa asal", S_BERSAUDARA)
add(2, "PENERIMA", "RELAWAN", "Desa bersaudara: siapkan fasilitas", ["Cek air bersih, MCK dan penerangan di tempat pengungsian", "Siapkan denah dan papan informasi pengungsi", "Koordinasi dengan relawan desa asal"], "Cek air, MCK, penerangan tempat pengungsian", f"{S_BERSAUDARA}; {S_DIY}")
add(2, "PENERIMA", "NAKES", "Desa bersaudara: siapkan pos", ["Siapkan pos kesehatan dan obat dasar", "Data fasilitas kesehatan terdekat", "Siapkan ruang khusus kelompok rentan"], "Siapkan pos kesehatan dan ruang kelompok rentan", S_DIY)
add(2, "PENERIMA", "TAKMIR", "Desa bersaudara: pengumuman", ["Umumkan kesiapan desa menerima saudara dari desa asal", "Siapkan masjid untuk ibadah dan informasi pengungsi", "Ajak warga gotong royong menyiapkan bantuan"], "Umumkan kesiapan menerima saudara desa asal", S_BERSAUDARA)
# Level III (Siaga)
add(3, "KRB3", "KADES", "Siaga: evakuasi kelompok rentan", ["Perintahkan evakuasi kelompok rentan dan ternak sesuai SOP Siaga", "Aktifkan posko 24 jam dan catat warga yang mengungsi", "Koordinasi tempat dan angkutan dengan desa bersaudara dan BPBD", "Larang aktivitas di area bahaya sesuai rekomendasi resmi"], "Evakuasi kel. rentan dan ternak, posko 24 jam", f"{S_SLEMAN}; {S_BERSAUDARA}")
add(3, "KRB3", "RELAWAN", "Siaga: evakuasi kelompok rentan", ["Data dan evakuasi kelompok rentan: lansia, difabel, ibu hamil, balita", "Bantu mengungsikan ternak ke lokasi yang disiapkan", "Jaga jalur evakuasi tetap lancar", "Siapkan evakuasi seluruh warga bila status naik"], "Data dan evakuasi kel. rentan dan ternak", S_SLEMAN)
add(3, "KRB3", "NAKES", "Siaga: dampingi warga rentan", ["Dampingi evakuasi warga sakit, difabel dan ibu hamil", "Bawa obat rutin warga rentan", "Buka pos kesehatan di tempat pengungsian"], "Dampingi evakuasi warga sakit dan rentan", f"{S_SLEMAN}; {S_DIY}")
add(3, "KRB3", "TAKMIR", "Siaga: umumkan evakuasi", ["Umumkan evakuasi kelompok rentan dan ternak dengan tenang", "Ulangi pengumuman berkala sesuai informasi resmi", "Tunjukkan arah titik kumpul"], "Umumkan evakuasi kel. rentan dan ternak", f"{S_SLEMAN}; {S_DESA}")
add(3, "KRB2_1", "KADES", "Siaga: siapkan evakuasi", ["Siapkan rencana evakuasi dan angkutan", "Data warga rentan yang siap diungsikan", "Pantau rekomendasi resmi dan hujan abu"], "Siapkan rencana evakuasi dan angkutan", f"{S_DESA}; {S_JATENG}")
add(3, "KRB2_1", "RELAWAN", "Siaga: bantu warga bersiap", ["Siapkan angkutan dan jalur evakuasi", "Bantu warga menyiapkan tas siaga", "Bagikan masker untuk hujan abu"], "Siapkan angkutan, tas siaga, masker", f"{S_JATENG}; {S_DESA}")
add(3, "KRB2_1", "NAKES", "Siaga: kesehatan warga", ["Siapkan masker dan obat gangguan pernapasan", "Pantau warga yang sesak napas", "Siapkan pendampingan warga rentan"], "Siapkan masker, pantau warga sesak napas", S_DESA)
add(3, "KRB2_1", "TAKMIR", "Siaga: pengumuman", ["Umumkan status resmi dan ajak siapkan tas siaga", "Imbau warga memakai masker saat hujan abu", "Sampaikan hanya informasi resmi"], "Umumkan status, ajak siapkan tas siaga", S_DESA)
add(3, "PENERIMA", "KADES", "Desa bersaudara: terima pengungsi", ["Buka tempat pengungsian untuk desa bersaudara", "Catat pengungsi yang datang: nama, asal, kebutuhan", "Koordinasi logistik dengan BPBD"], "Buka tempat pengungsian, catat pengungsi", f"{S_BERSAUDARA}; {S_DIY}")
add(3, "PENERIMA", "RELAWAN", "Desa bersaudara: sambut pengungsi", ["Sambut dan arahkan pengungsi ke tempatnya", "Siapkan kandang atau lahan untuk ternak pengungsi", "Atur air bersih, MCK dan penerangan"], "Sambut pengungsi, siapkan tempat ternak", f"{S_BERSAUDARA}; {S_SLEMAN}")
add(3, "PENERIMA", "NAKES", "Desa bersaudara: pos kesehatan", ["Buka pos kesehatan untuk pengungsi", "Periksa kelompok rentan yang datang", "Catat kebutuhan obat rutin pengungsi"], "Buka pos kesehatan, periksa kel. rentan", S_DIY)
add(3, "PENERIMA", "TAKMIR", "Desa bersaudara: pengumuman", ["Umumkan kedatangan saudara pengungsi dan ajak membantu", "Buka masjid untuk istirahat dan ibadah pengungsi", "Sampaikan hanya informasi resmi"], "Umumkan kedatangan pengungsi, ajak membantu", S_BERSAUDARA)
# Level IV (Awas)
add(4, "KRB3", "KADES", "Awas: evakuasi seluruh warga", ["Perintahkan evakuasi seluruh warga dari area bahaya sekarang", "Pastikan tidak ada warga tertinggal, cek per dusun", "Catat semua warga di tempat pengungsian", "Koordinasi dapur umum dan logistik dengan BPBD"], "Evakuasi SELURUH warga sekarang, cek per dusun", f"{S_SLEMAN}; {S_DIY}")
add(4, "KRB3", "RELAWAN", "Awas: evakuasi seluruh warga", ["Evakuasi seluruh warga, utamakan kelompok rentan", "Sisir rumah per dusun, pastikan sudah kosong", "Jaga jalur evakuasi dan cegah warga kembali", "Bantu pendataan di tempat pengungsian"], "Evakuasi seluruh warga, sisir rumah per dusun", S_SLEMAN)
add(4, "KRB3", "NAKES", "Awas: kesehatan saat evakuasi", ["Dampingi evakuasi warga sakit dan rentan", "Tangani luka dan gangguan napas di pengungsian", "Pastikan obat rutin warga tersedia"], "Dampingi evakuasi, tangani luka dan sesak napas", S_DIY)
add(4, "KRB3", "TAKMIR", "Awas: umumkan evakuasi", ["Umumkan evakuasi seluruh warga sekarang", "Ulangi pengumuman sampai warga keluar area bahaya", "Sampaikan titik kumpul dan jalur evakuasi"], "Umumkan evakuasi seluruh warga sekarang", f"{S_SLEMAN}; {S_DESA}")
add(4, "KRB2_1", "KADES", "Awas: siaga penuh", ["Siapkan evakuasi bila rekomendasi resmi meluas", "Data warga dan angkutan siaga", "Bantu desa tetangga yang mengungsi"], "Siaga penuh, siapkan evakuasi bila meluas", f"{S_DESA}; {S_JATENG}")
add(4, "KRB2_1", "RELAWAN", "Awas: siaga penuh", ["Siagakan angkutan dan jalur evakuasi", "Bagikan masker, lindungi sumber air dari abu", "Bantu arus pengungsi yang melewati desa"], "Siagakan angkutan, bagikan masker", f"{S_JATENG}; {S_DESA}")
add(4, "KRB2_1", "NAKES", "Awas: kesehatan warga", ["Siapkan pos kesehatan dan masker", "Pantau warga dengan gangguan napas", "Dampingi warga rentan"], "Siapkan pos kesehatan dan masker", S_DIY)
add(4, "KRB2_1", "TAKMIR", "Awas: pengumuman", ["Umumkan status resmi dan imbau tetap siaga", "Imbau warga memakai masker dan menutup sumber air", "Sampaikan hanya informasi resmi"], "Umumkan status resmi, imbau pakai masker", S_DESA)
add(4, "PENERIMA", "KADES", "Desa bersaudara: pengungsian penuh", ["Buka seluruh tempat pengungsian dan catat pengungsi", "Aktifkan dapur umum bersama BPBD", "Laporkan jumlah dan kebutuhan pengungsi ke BPBD"], "Buka semua tempat pengungsian, dapur umum", f"{S_BERSAUDARA}; {S_SLEMAN}")
add(4, "PENERIMA", "RELAWAN", "Desa bersaudara: kelola pengungsian", ["Atur penempatan pengungsi per keluarga atau dusun", "Kelola dapur umum dan distribusi logistik", "Sediakan tempat untuk ternak pengungsi"], "Atur penempatan pengungsi, kelola dapur umum", f"{S_DIY}; {S_BERSAUDARA}")
add(4, "PENERIMA", "NAKES", "Desa bersaudara: pos 24 jam", ["Jaga pos kesehatan 24 jam di pengungsian", "Prioritaskan lansia, ibu hamil, balita dan difabel", "Pantau penyakit menular dan sanitasi"], "Pos kesehatan 24 jam, prioritaskan kel. rentan", S_DIY)
add(4, "PENERIMA", "TAKMIR", "Desa bersaudara: pengumuman", ["Umumkan kebutuhan bantuan dan ajak warga gotong royong", "Buka masjid untuk pengungsi", "Sampaikan hanya informasi resmi"], "Umumkan kebutuhan bantuan, ajak gotong royong", S_BERSAUDARA)

G = {}
def gadd(zone, role, judul, aksi, sms, sumber):
    G[(zone, role)] = (judul, aksi, sms, sumber)

gadd("GT_LOKASI", "KADES", "Tindak lanjut gerakan tanah", ["Baca rekomendasi resmi untuk lokasi kejadian", "Batasi akses ke area longsoran dan retakan", "Data rumah dan warga terdampak, laporkan ke BPBD"], "Ikuti rekomendasi resmi, batasi akses lokasi", S_DESA)
gadd("GT_LOKASI", "RELAWAN", "Tindak lanjut gerakan tanah", ["Pasang tanda bahaya di sekitar longsoran atau retakan", "Pantau retakan baru dan rembesan air", "Bantu warga terdampak pindah sementara"], "Pasang tanda bahaya, pantau retakan baru", f"{S_DESA}; {S_GT}")
gadd("GT_LOKASI", "NAKES", "Tindak lanjut gerakan tanah", ["Periksa kesehatan warga terdampak", "Siapkan pos kesehatan bila ada pengungsi", "Data warga rentan yang terdampak"], "Periksa warga terdampak, siapkan pos kesehatan", S_DESA)
gadd("GT_LOKASI", "TAKMIR", "Tindak lanjut gerakan tanah", ["Umumkan larangan mendekati lokasi longsor", "Ajak warga melapor bila ada retakan baru", "Sampaikan hanya informasi resmi"], "Umumkan larangan mendekati lokasi longsor", S_DESA)
gadd("GT_SEKITAR", "KADES", "Gerakan tanah di desa tetangga", ["Informasikan kejadian di desa tetangga kepada warga", "Periksa lereng dan tebing di desa sendiri", "Siapkan jalur dan titik kumpul evakuasi"], "Waspada, periksa lereng desa, siapkan jalur", f"{S_DESA}; {S_GT}")
gadd("GT_SEKITAR", "RELAWAN", "Gerakan tanah di desa tetangga", ["Cek retakan tanah dan rembesan di lereng desa", "Pantau lereng saat hujan lebat", "Laporkan tanda gerakan tanah ke kepala desa"], "Cek retakan dan rembesan di lereng desa", S_GT)
gadd("GT_SEKITAR", "NAKES", "Gerakan tanah di desa tetangga", ["Siaga membantu desa tetangga", "Data warga rentan yang tinggal di lereng", "Siapkan perlengkapan P3K"], "Siaga bantu desa tetangga, siapkan P3K", S_DESA)
gadd("GT_SEKITAR", "TAKMIR", "Gerakan tanah di desa tetangga", ["Umumkan kejadian dan ajak warga waspada", "Imbau warga menjauhi tebing saat hujan", "Sampaikan hanya informasi resmi"], "Umumkan kejadian, imbau jauhi tebing saat hujan", S_GT)
gadd("GT_PRAKIRAAN", "KADES", "Prakiraan gerakan tanah bulan ini", ["Sampaikan prakiraan gerakan tanah bulan ini kepada warga", "Susun jadwal ronda lereng selama musim hujan", "Pastikan jalur dan titik kumpul evakuasi siap"], "Sampaikan prakiraan, susun jadwal ronda lereng", f"{S_GT}; {S_DESA}")
gadd("GT_PRAKIRAAN", "RELAWAN", "Prakiraan gerakan tanah bulan ini", ["Ronda lereng bila hujan turun lebih dari 2 jam", "Cek retakan, rembesan, pohon atau tiang miring", "Siapkan alat dan jalur evakuasi"], "Ronda lereng bila hujan > 2 jam", S_GT)
gadd("GT_PRAKIRAAN", "NAKES", "Prakiraan gerakan tanah bulan ini", ["Data warga rentan yang tinggal di lereng", "Siapkan perlengkapan P3K", "Koordinasi siaga dengan puskesmas"], "Data warga rentan di lereng, siapkan P3K", S_DESA)
gadd("GT_PRAKIRAAN", "TAKMIR", "Prakiraan gerakan tanah bulan ini", ["Umumkan prakiraan dan imbau waspada saat hujan", "Imbau warga melapor bila melihat retakan", "Sampaikan hanya informasi resmi"], "Umumkan prakiraan, imbau waspada saat hujan", S_GT)
gadd("GT_HUJAN", "KADES", "Hujan lebat di zona rawan", ["Aktifkan siaga: hujan lebat di zona prakiraan tinggi", "Siapkan evakuasi warga di lereng dan bawah tebing", "Pantau laporan relawan setiap saat"], "Siaga: hujan lebat, siapkan evakuasi lereng", f"{S_GT}; {S_DESA}")
gadd("GT_HUJAN", "RELAWAN", "Hujan lebat di zona rawan", ["Ronda lereng sekarang, cek retakan dan rembesan", "Ungsikan warga di bawah tebing bila ada tanda bahaya", "Jauhkan warga dari tebing dan aliran sungai"], "Ronda lereng sekarang, cek retakan", S_GT)
gadd("GT_HUJAN", "NAKES", "Hujan lebat di zona rawan", ["Siagakan pos kesehatan", "Dampingi evakuasi warga rentan", "Siapkan perlengkapan P3K"], "Siagakan pos kesehatan dan P3K", S_DESA)
gadd("GT_HUJAN", "TAKMIR", "Hujan lebat di zona rawan", ["Umumkan hujan lebat dan imbau menjauhi tebing", "Ajak warga di lereng bersiap mengungsi", "Sampaikan hanya informasi resmi"], "Umumkan hujan lebat, imbau jauhi tebing", f"{S_GT}; {S_DESA}")


E = {
    "KADES": ("Gempa bumi: periksa desa", ["Data rumah dan fasilitas umum yang rusak", "Larang warga masuk bangunan yang retak berat", "Laporkan kerusakan dan korban ke BPBD"], "Data kerusakan rumah, laporkan ke BPBD", S_DESA),
    "RELAWAN": ("Gempa bumi: periksa lingkungan", ["Periksa retakan bangunan dan tebing di desa", "Jauhkan warga dari tebing, terutama saat hujan", "Waspadai gempa susulan, tetap di area terbuka"], "Periksa bangunan dan tebing, waspada susulan", f"{S_DESA}; {S_GT}"),
    "NAKES": ("Gempa bumi: siaga kesehatan", ["Periksa warga yang terluka", "Dampingi warga rentan dan lansia", "Siapkan perlengkapan P3K"], "Periksa warga terluka, siapkan P3K", S_DESA),
    "TAKMIR": ("Gempa bumi: pengumuman", ["Umumkan agar warga tetap tenang dan menjauhi bangunan retak", "Ajak warga hanya percaya informasi resmi", "Sampaikan lokasi titik kumpul"], "Umumkan tetap tenang, jauhi bangunan retak", S_DESA),
}


def card(id_, hazard, level, zone, role, row):
    judul, aksi, sms, sumber = row
    return {"id": id_, "hazard": hazard, "level": level, "zone": zone, "role": role, "judul": judul,
            "aksi": aksi, "sms_ringkas": sms, "sumber_panduan": sumber}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    gunung = [card(f"gunungapi-{lv}-{z}-{r}", "volcano", lv, z, r, row) for (lv, z, r), row in V.items()]
    gerak = [card(f"gerakan-tanah-{z}-{r}", "ground_movement", None, z, r, row) for (z, r), row in G.items()]
    gempa = [card(f"gempa-GEMPA-{r}", "earthquake", None, "GEMPA", r, row) for r, row in E.items()]
    for name, data in (("gunungapi.yaml", gunung), ("gerakan_tanah.yaml", gerak), ("gempa.yaml", gempa)):
        (OUT / name).write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120),
                                encoding="utf-8")
    print(f"{len(gunung)} volcano, {len(gerak)} ground-movement, {len(gempa)} earthquake cards")


if __name__ == "__main__":
    main()
