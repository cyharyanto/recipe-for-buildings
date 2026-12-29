#!/usr/bin/env python3
"""What cannot be seen in the model: python3 specification.py prints it. For people on site, so in Indonesian. What can be drawn stands in the model and not here."""

SPECIFICATION = {
    "Struktur": [
        "Beton fc 25 MPa, faktor air semen paling tinggi 0,50; besi BjTS 420. Rawat basah tujuh hari.",
        "Dinding bata ringan diangkur ke kolom, celah 20 mm di bawah balok diisi bahan lentur.",
        "Tanah dasar rakit dipadatkan; bila ditemui lumpur, gambut, atau urugan lepas, berhenti dan tanya insinyur.",
        "Tangga baja: ujung atas ditumpu bebas 50 mm, agar tidak ikut menahan gempa.",
    ],
    "Air dan lembap": [
        "Lapisan kedap di seluruh lantai kamar mandi, naik 200 mm di dinding dan 1,8 m di pancuran; juga di balkon, ruang cuci, dan pelat di atas mobil.",
        "Plester kedap 300 mm di kaki dinding luar; lembar plastik 0,2 mm di bawah rakit.",
        "Kipas kamar mandi dan kipas jemuran menyala sendiri saat udara lembap; lampunya merah bila macet.",
        "Pipa panas dan leher angsa di bawah wastafel KM bawah dibungkus, agar lutut tidak tersentuh panas. Tirai pancuran di kedua KM.",
        "Setiap saringan, wastafel, dan bak cuci memakai leher angsa dengan air 50 mm; pipa tegak mesin cuci juga.",
        "Pancuran dengan termostat yang berhenti di 38 derajat; pemanas dengan katup pengaman.",
        "Dinding ke tetangga dilapis kedap sebelum tetangga menutupnya. Penutup celah lepas di satu sisi.",
        "Tutup tangki septik dan bak kontrol berkunci dan tahan diinjak; tutup di jalan masuk rata dengan lantainya.",
        "Tangki air berpelampung; luapannya menetes terlihat ke taman. Semua lubang tangki berkasa nyamuk.",
    ],
    "Listrik": [
        "Setiap sirkuit dengan pemutus arus bocor 30 mA; pembumian diukur sebelum dihuni.",
        "Stopkontak berpenutup anak. Di teras dan dekat mobil: kedap percikan IP44. Lampu kamar mandi IP44.",
        "Alarm asap dan alarm panas dapur saling terhubung lewat radio; satu berbunyi, semua berbunyi. Tombol panggil di tempat tidur dan KM bawah.",
        "Kabel dalam pipa, dapat ditarik ulang. Panel dengan ruang cadangan enam modul.",
    ],
    "Gas dan dapur": [
        "Selang baja dan pengatur tekanan dengan pemutus; keran penutup di kotak gas di luar.",
        "Kompor dengan pemutus api otomatis dan pengatur waktu. Lemari di bawah bak cuci dan kompor berpengunci anak. Dinding belakang kompor keramik setinggi 600 mm.",
    ],
    "Pintu, jendela, tangga": [
        "Lantai kamar mandi, teras, jalan masuk, dan di depan bak cuci serta pintu taman kasar saat basah. Anak tangga berpinggir kasar dan berwarna beda.",
        "Pintu geser dengan rel tertutup, gagang yang dapat dipegang dengan tangan lemah, dan kunci yang dapat dibuka dari luar.",
        "Kaca pintu dan kaca sampai lantai: tempered 8 mm dengan garis tanda setinggi mata. Kaca atap berlapis.",
        "Semua jendela memakai kasa anyaman baja nirkarat dalam rangka terkunci, tanpa teralis, jadi boleh dibuka penuh. Ia menahan dorongan seorang anak dan pencuri; pembuatnya menyerahkan bukti uji. Separuh kasa J8 terbuka dari dalam tanpa kunci. Pintu kaca dan pintu depan punya kait kedua 1,55 m tinggi, tanpa kunci.",
        "Lemari dan rak lebih tinggi dari 1,2 m diangkur ke dinding, dua angkur tiap lemari atau rak, agar tidak roboh bila dipanjat anak. Lemari di bawah tangga terbuka juga dari dalam.",
        "Papan penutup lubang lemari, unit kanan: dua lapis gipsum di tiap sisi dengan wol mineral, setara dinding bata ringan untuk suara dan asap.",
    ],
    "Panas dan tampilan": [
        "Atap warna terang dengan busa 50 mm; wol mineral 100 mm di atas plafon atas; ruang atap berkisi.",
        "Cat dinding luar warna terang. Kolom dan balok yang terlihat di ruang dalam diplester dan dicat seperti dinding. Sela 20 mm di atas dinding diisi busa dan sealant lentur yang dapat dicat. Panel lantai di celah: pelat baja 6 mm berlapis motif kayu, tidak licin. Kayu bersertifikat; semua sambungan tangga dan kisi memakai baut agar dapat dilepas.",
    ],
}


def as_text():
    return "\n".join(line for part, lines in SPECIFICATION.items() for line in (f"\n{part}", *(f"  - {q}" for q in lines))).strip()


if __name__ == "__main__":
    print(as_text())
