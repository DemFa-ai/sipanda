"""Penataan label diagram agar tidak saling menimpa. Tanpa GUI, jadi bisa dites langsung.

Semua koordinat adalah koordinat scene (px). Persegi ditulis (x0, y0, x1, y1).

Cara kerja: tiap label (nama bus, tegangan bus, keterangan "Tegangan rendah", teks komponen,
label saluran) punya beberapa kandidat posisi yang diurutkan dari yang paling disukai.
Yang dipilih adalah kandidat berbiaya terkecil:

    biaya = nilai "suka" kandidat + hukuman tiap tabrakan

Tabrakan dihitung terhadap rintangan tetap (batang bus, garis saluran, simbol komponen) dan
terhadap label lain. Label ditempatkan menurut urutan prioritas, lalu beberapa putaran
penyempurnaan agar label yang ditempatkan lebih awal juga memberi ruang bagi yang belakangan.
"""
# Docstring modul. Penataan label diagram agar tidak saling menimpa, tanpa GUI. Semua koordinat
# adalah koordinat *scene* (px kanvas); persegi ditulis `(x0, y0, x1, y1)`. Cara kerja: tiap label
# (nama bus, tegangan bus, keterangan "Tegangan rendah", teks komponen, label saluran) punya
# beberapa kandidat posisi yang diurutkan dari yang paling disukai. Yang dipilih adalah kandidat
# berbiaya terkecil, dengan `biaya = nilai "suka" + hukuman tiap tabrakan`. Tabrakan dihitung
# terhadap rintangan tetap (batang bus, garis saluran, simbol) dan label lain. Label ditempatkan
# menurut prioritas, lalu beberapa putaran penyempurnaan.
#
# Impor `dataclass`. Konstanta pengatur: `TABRAK` (hukuman dasar 100, lebih besar dari biaya geser
# mana pun sehingga menghindari tabrakan selalu diutamakan), `MARGIN` (jarak aman label ke
# rintangan, 3 px), `MARGIN_LABEL` (jarak antar-label, 1 px per sisi sehingga total 2 px), `LANGKAH`
# (selisih geser kandidat sepanjang batang/saluran, 10 px), `TEBAL_GARIS` dan `SETENGAH_BAR`
# (setengah tebal rintangan garis saluran dan batang bus).
from dataclasses import dataclass

TABRAK = 100.0       # hukuman dasar tiap tabrakan (lebih besar dari biaya geser mana pun)
MARGIN = 3.0         # jarak aman label ke rintangan
MARGIN_LABEL = 1.0   # separuh jarak aman antar-label (dua label: 2 px)
LANGKAH = 10.0       # selisih geser kandidat sepanjang batang atau saluran
TEBAL_GARIS = 1.5    # setengah tebal rintangan untuk garis saluran
SETENGAH_BAR = 4.0   # setengah tebal rintangan untuk batang bus

# `UKURAN_SIMBOL`: ukuran rintangan (setengah lebar, setengah tinggi) di sekeliling titik tengah
# tiap tipe komponen. Grid dan PV 23×23, trafo 15×24, beban 16×16.
# ukuran rintangan simbol (setengah lebar, setengah tinggi) di sekitar titik tengah komponen
UKURAN_SIMBOL = {
    "grid": (23, 23), "gen": (23, 23), "trafo": (15, 24), "load": (16, 16),
}


# Fungsi geometri persegi. `persegi(x, y, w, h)` membuat persegi dari pojok kiri-atas dan ukuran.
# `lebarkan(r, d)` memperbesar persegi `d` ke semua sisi (untuk margin). `luas_tindih(a, b)`
# menghitung luas irisan dua persegi: lebar irisan `w` = batas kanan terkecil dikurangi batas kiri
# terbesar, `h` serupa; jika keduanya positif luasnya `w*h`, selain itu 0. `ada_tindih` benar bila
# luas irisan lebih dari 0,5 (toleransi kecil agar sentuhan tepi tidak dihitung).
def persegi(x, y, w, h):
    return (x, y, x + w, y + h)


def lebarkan(r, d):
    return (r[0] - d, r[1] - d, r[2] + d, r[3] + d)


def luas_tindih(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def ada_tindih(a, b):
    return luas_tindih(a, b) > 0.5


# Kelas data `Label`: `kunci` (identitas, mis. `("bus","bus1","nama")`), `lebar`/`tinggi` teks,
# `calon` (daftar `(x, y, suka)` dengan x, y pojok kiri-atas), `urutan` (kecil = ditempatkan lebih
# dulu), `pilihan` (indeks kandidat terpilih). `__post_init__` berjalan otomatis setelah konstruktor
# dataclass: mengurutkan kandidat menurut nilai `suka` (urut Python bersifat stabil sehingga
# kandidat bernilai sama tetap pada urutan awal).
@dataclass
class Label:
    kunci: tuple
    lebar: float
    tinggi: float
    calon: list              # [(x, y, suka)] x, y = pojok kiri-atas
    urutan: int = 0          # kecil = ditempatkan lebih dulu
    pilihan: int = 0         # indeks kandidat terpilih

    def __post_init__(self):
        self.calon = sorted(self.calon, key=lambda c: c[2])   # stabil: urutan awal terjaga

    # `persegi(i=None)` mengembalikan persegi label pada kandidat ke-`i` (atau yang terpilih bila
    # `i` kosong). `posisi` (property) mengembalikan `(x, y)` kandidat terpilih.
    def persegi(self, i=None):
        x, y, _ = self.calon[self.pilihan if i is None else i]
        return persegi(x, y, self.lebar, self.tinggi)

    @property
    def posisi(self):
        x, y, _ = self.calon[self.pilihan]
        return (x, y)


# `_biaya(rect, rintangan, lain)`: menghitung total hukuman tabrakan satu persegi. Pertama
# diperlebar `MARGIN` dan diuji terhadap tiap rintangan tetap: bila irisan lebih dari 0,5, ditambah
# `TABRAK + luas/4` (makin besar irisan makin mahal). Lalu diperlebar `MARGIN_LABEL` dan diuji
# terhadap label lain dengan cara yang sama.
def _biaya(rect, rintangan, lain):
    uji = lebarkan(rect, MARGIN)
    total = 0.0
    for r in rintangan:
        a = luas_tindih(uji, r)
        if a > 0.5:
            total += TABRAK + a / 4
    uji = lebarkan(rect, MARGIN_LABEL)
    for r in lain:
        a = luas_tindih(uji, r)
        if a > 0.5:
            total += TABRAK + a / 4
    return total


# `tata(labels, rintangan, putaran=3)`: algoritma penempatan utama. `urut` = label diurutkan menurut
# prioritas. `terpasang` adalah kamus kunci ke persegi label yang sudah ditempatkan.
def tata(labels, rintangan, putaran=3):
    """Pilih kandidat tiap label. Mengisi Label.pilihan dan mengembalikan daftar label."""
    urut = sorted(labels, key=lambda l: l.urutan)
    terpasang = {}

    # Fungsi dalam `pilih(l)`: mengumpulkan persegi label lain yang sudah terpasang (`lain`), lalu
    # mencoba tiap kandidat berurutan. Biaya = nilai suka + hukuman tabrakan. Karena kandidat sudah
    # terurut menurut `suka`, begitu `suka` sebuah kandidat sudah tidak lebih kecil dari biaya
    # terbaik saat ini, sisanya tidak mungkin lebih baik dan perulangan dihentikan (`break`,
    # optimasi). Mengembalikan indeks kandidat terbaik.
    def pilih(l):
        lain = [r for k, r in terpasang.items() if k != l.kunci]
        terbaik, idx = None, 0
        for i, (x, y, suka) in enumerate(l.calon):
            if terbaik is not None and suka >= terbaik:
                break                      # sisanya tidak mungkin lebih baik
            b = suka + _biaya(persegi(x, y, l.lebar, l.tinggi), rintangan, lain)
            if terbaik is None or b < terbaik:
                terbaik, idx = b, i
        return idx

    # Putaran pertama: tiap label (urutan prioritas) memilih kandidat dan persegi pilihannya
    # didaftarkan. Lalu hingga `putaran - 1` putaran penyempurnaan: tiap label memilih ulang
    # mengingat label lain yang kini sudah ada; jika pilihan berubah, diperbarui dan `berubah=True`.
    # Bila satu putaran tak ada perubahan, berhenti lebih awal. Mengembalikan daftar label (yang
    # sudah terisi `pilihan`).
    for l in urut:
        l.pilihan = pilih(l)
        terpasang[l.kunci] = l.persegi()
    for _ in range(max(0, putaran - 1)):
        berubah = False
        for l in urut:
            baru = pilih(l)
            if baru != l.pilihan:
                l.pilihan = baru
                terpasang[l.kunci] = l.persegi()
                berubah = True
        if not berubah:
            break
    return labels


# `_urut_x(kiri, kanan, lebar, x_awal)` membuat kandidat posisi x sepanjang batang bus: posisi awal,
# posisi rapat ke ujung kanan, ujung kiri, lalu sapuan tiap `LANGKAH` px selama label masih muat (`x
# + lebar <= kanan + 6`). Duplikat (dibulatkan 1 desimal) dibuang dengan himpunan `lihat`.
# ── pembuat kandidat ──────────────────────────────────────────────────────
def _urut_x(kiri, kanan, lebar, x_awal):
    """Posisi x kandidat sepanjang batang: posisi awal, ujung kanan, dan sapuan tiap LANGKAH."""
    xs = [x_awal, kanan - lebar, kiri]
    x = kiri + LANGKAH
    while x + lebar <= kanan + 6:
        xs.append(x)
        x += LANGKAH
    hasil, lihat = [], set()
    for x in xs:
        k = round(x, 1)
        if k not in lihat:
            lihat.add(k)
            hasil.append(x)
    return hasil


# `calon_sepanjang_bar(...)`: kandidat label di atas dan di bawah batang bus. `utama`
# ("atas"/"bawah") adalah sisi yang disukai; sisi lain dikenai hukuman 45. Tersedia `baris` baris
# (default 2); baris kedua dikenai +25 dan diletakkan lebih jauh. Rumus y: sisi atas `cy - jarak -
# th - r*(th+2)`, sisi bawah `cy + jarak - 2 + r*(th+2)`. Nilai suka = hukuman sisi + hukuman baris
# + `0.08` dikali jarak dari x awal (makin jauh makin kurang disukai).
def calon_sepanjang_bar(kiri, kanan, cy, tw, th, x_awal, utama, jarak=14.0, baris=2):
    """Kandidat label di atas dan di bawah batang bus.

    `utama` = "atas" atau "bawah": sisi yang disukai. Sisi lain dikenai hukuman, begitu pula
    baris kedua yang lebih jauh dari batang. Makin jauh dari x_awal, makin tidak disukai.
    """
    hasil = []
    for sisi in ("atas", "bawah"):
        hukuman = 0.0 if sisi == utama else 45.0
        for r in range(baris):
            if sisi == "atas":
                y = cy - jarak - th - r * (th + 2)
            else:
                y = cy + jarak - 2 + r * (th + 2)
            for x in _urut_x(kiri, kanan, tw, x_awal):
                hasil.append((x, y, hukuman + r * 25.0 + abs(x - x_awal) * 0.08))
    return hasil


# `calon_teks_simpul(...)`: kandidat blok teks di samping simbol komponen. Pilihan utama: di kanan
# simbol sejajar tengah (nilai 0), lalu digeser naik/turun 15 dan 30 px dengan nilai suka naik (6,
# 12); versi sisi kiri mendapat tambahan 20. Terakhir kandidat di bawah (40) dan di atas (45)
# simbol, dihitung dari `UKURAN_SIMBOL`.
def calon_teks_simpul(cx, cy, tw, th, teks_x, jenis):
    """Kandidat blok teks di samping simbol: kanan (utama), kiri, lalu bawah dan atas."""
    sx, sy = UKURAN_SIMBOL.get(jenis, (23, 23))
    hasil = []
    for geser, nilai in ((0, 0.0), (-15, 6.0), (15, 6.0), (-30, 12.0), (30, 12.0)):
        hasil.append((cx + teks_x, cy - th / 2 + geser, nilai))
        hasil.append((cx - teks_x - tw, cy - th / 2 + geser, nilai + 20.0))
    hasil.append((cx - tw / 2, cy + sy + 6, 40.0))
    hasil.append((cx - tw / 2, cy - sy - 6 - th, 45.0))
    return hasil


# `calon_saluran(titik, tw, th)`: kandidat label saluran di sekitar dua segmen terpanjangnya.
# `titik` = daftar titik jalur siku. `zip(titik, titik[1:])` memasangkan titik berurutan menjadi
# segmen; segmen kurang dari 8 px diabaikan; sisanya diurutkan dari yang terpanjang.
def calon_saluran(titik, tw, th):
    """Kandidat label saluran di sekitar dua segmen terpanjang.

    Segmen tegak: label di kanan atau kiri garis. Segmen mendatar: di atas atau di bawah garis,
    boleh digeser melewati ujung segmen (berguna untuk saluran pendek di antara dua bus).
    """
    segmen = []
    for p, q in zip(titik, titik[1:]):
        panjang = abs(q[0] - p[0]) + abs(q[1] - p[1])
        if panjang >= 8:
            segmen.append((panjang, p, q))
    segmen.sort(key=lambda s: -s[0])
    # Untuk tiap segmen (maks 2; yang kedua dikenai dasar +20): hitung titik tengah. Jika segmen
    # tegak (perubahan x tidak lebih besar dari y): label di kanan (`mx + 12`) atau kiri (`mx - 12 -
    # tw`) garis, boleh digeser sepanjang segmen tiap `LANGKAH` selama muat (`geser` berisi 0, -d,
    # +d, ...). Nilai suka: dasar + 0,15 dikali jarak geser; sisi kiri +8.
    hasil = []
    for rank, (panjang, p, q) in enumerate(segmen[:2]):
        dasar = rank * 20.0
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        if abs(q[0] - p[0]) <= abs(q[1] - p[1]):        # tegak
            batas = max(0.0, panjang / 2 - th / 2)
            geser = [0.0]
            d = LANGKAH
            while d <= batas:
                geser += [-d, d]
                d += LANGKAH
            for d in geser:
                hasil.append((mx + 12, my + d - th / 2, dasar + abs(d) * 0.15))
                hasil.append((mx - 12 - tw, my + d - th / 2, dasar + 8.0 + abs(d) * 0.15))
        # Segmen mendatar: label di atas atau di bawah garis, dan geser boleh melewati ujung segmen
        # (berguna untuk saluran pendek antara dua bus). Empat variasi vertikal (atas dan bawah
        # dengan satu atau dua baris tinggi). Bila tidak ada kandidat sama sekali (segmen terlalu
        # pendek), dipakai kandidat darurat di dekat titik pertama. Mengembalikan daftar kandidat.
        else:                                            # mendatar
            batas = panjang / 2 + tw / 2
            geser = [0.0]
            d = LANGKAH
            while d <= batas:
                geser += [-d, d]
                d += LANGKAH
            for d in geser:
                x = mx + d - tw / 2
                s = dasar + abs(d) * 0.15
                hasil.append((x, my - th - 8, s))
                hasil.append((x, my + 8, s + 8.0))
                hasil.append((x, my - 2 * th - 10, s + 30.0))
                hasil.append((x, my + th + 10, s + 38.0))
    if not hasil and titik:
        hasil.append((titik[0][0] + 12, titik[0][1] - th / 2, 0.0))
    return hasil


# `tata_diagram(bus, simpul, saluran)`: pintu masuk modul. Docstring merinci format masukan: `bus`
# (id, titik tengah, lebar, ukuran teks nama/info/badge), `simpul` (grid/PV/beban/trafo dengan
# ukuran teks), `saluran` (daftar titik dan ukuran label). Keluarannya posisi pojok kiri-atas tiap
# label.
# ── penataan seluruh diagram ──────────────────────────────────────────────
def tata_diagram(bus, simpul, saluran):
    """Tentukan posisi semua label.

    bus:     [{"id", "cx", "cy", "lebar", "nama": (w, h), "info": (w, h), "badge": (w, h) | None}]
    simpul:  [{"id", "cx", "cy", "jenis", "teks": (w, h), "teks_x"}]      grid / gen / load / trafo
    saluran: [{"id", "titik": [(x, y), ...], "label": (w, h) | None}]

    Mengembalikan pojok kiri-atas tiap label (koordinat scene):
    {"bus": {id: {"nama": (x, y), "info": (x, y), "badge": (x, y) | None}},
     "simpul": {id: (x, y)}, "saluran": {id: (x, y)}}
    """
    # Menyusun daftar rintangan tetap: tiap batang bus menjadi persegi tipis sepanjang batang; tiap
    # simbol komponen menjadi persegi ukuran `UKURAN_SIMBOL`; tiap segmen saluran menjadi persegi
    # tipis di sepanjang garis (diperlebar `TEBAL_GARIS`).
    rintangan = []
    for b in bus:
        rintangan.append((b["cx"] - b["lebar"] / 2, b["cy"] - SETENGAH_BAR,
                          b["cx"] + b["lebar"] / 2, b["cy"] + SETENGAH_BAR))
    for s in simpul:
        sx, sy = UKURAN_SIMBOL.get(s["jenis"], (23, 23))
        rintangan.append((s["cx"] - sx, s["cy"] - sy, s["cx"] + sx, s["cy"] + sy))
    for l in saluran:
        for p, q in zip(l["titik"], l["titik"][1:]):
            rintangan.append((min(p[0], q[0]) - TEBAL_GARIS, min(p[1], q[1]) - TEBAL_GARIS,
                              max(p[0], q[0]) + TEBAL_GARIS, max(p[1], q[1]) + TEBAL_GARIS))

    # Membuat label untuk tiap bus: nama (urutan 0, disukai di atas), info tegangan (urutan 1,
    # disukai di bawah), dan badge (urutan 1, mis. "Tegangan rendah") bila ada, dengan posisi awal
    # di dekat ujung kanan batang dan jarak 15 px.
    labels = []
    for b in bus:
        kiri, kanan = b["cx"] - b["lebar"] / 2, b["cx"] + b["lebar"] / 2
        nw, nh = b["nama"]
        labels.append(Label(("bus", b["id"], "nama"), nw, nh,
                            calon_sepanjang_bar(kiri, kanan, b["cy"], nw, nh, kiri, "atas"), 0))
        iw, ih = b["info"]
        labels.append(Label(("bus", b["id"], "info"), iw, ih,
                            calon_sepanjang_bar(kiri, kanan, b["cy"], iw, ih, kiri, "bawah"), 1))
        if b.get("badge"):
            bw, bh = b["badge"]
            labels.append(Label(("bus", b["id"], "badge"), bw, bh,
                                calon_sepanjang_bar(kiri, kanan, b["cy"], bw, bh,
                                                    kanan + 6 - bw, "atas", jarak=15.0), 1))
    # Label teks tiap simpul (`calon_teks_simpul`, urutan 0) dan label tiap saluran bila ada
    # (`calon_saluran`, urutan 2 sehingga ditempatkan paling akhir).
    for s in simpul:
        tw, th = s["teks"]
        labels.append(Label(("simpul", s["id"]), tw, th,
                            calon_teks_simpul(s["cx"], s["cy"], tw, th, s["teks_x"], s["jenis"]), 0))
    for l in saluran:
        if l.get("label"):
            lw, lh = l["label"]
            labels.append(Label(("saluran", l["id"]), lw, lh, calon_saluran(l["titik"], lw, lh), 2))

    # Memanggil `tata(labels, rintangan)` lalu menyusun kamus hasil: `bus` (nama, info, badge;
    # awalnya `None`), `simpul`, dan `saluran`. Tiap label diisi ke tempatnya berdasarkan elemen
    # pertama `kunci` ("bus", "simpul", selain itu saluran). Mengembalikan kamus posisi.
    tata(labels, rintangan)

    hasil = {"bus": {b["id"]: {"nama": None, "info": None, "badge": None} for b in bus},
             "simpul": {}, "saluran": {}}
    for lb in labels:
        if lb.kunci[0] == "bus":
            hasil["bus"][lb.kunci[1]][lb.kunci[2]] = lb.posisi
        elif lb.kunci[0] == "simpul":
            hasil["simpul"][lb.kunci[1]] = lb.posisi
        else:
            hasil["saluran"][lb.kunci[1]] = lb.posisi
    return hasil
