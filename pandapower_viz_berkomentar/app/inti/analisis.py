"""Analisis hasil power flow dalam bahasa sehari-hari.

Murni Python: tidak mengimpor GUI maupun pandapower, jadi bisa dites langsung.
Masukannya adalah Proyek (model.py) dan dict `hasil` dari engine.jalankan().
"""
# Docstring modul. Analisis hasil power flow dalam bahasa sehari-hari. Murni Python: tidak mengimpor
# GUI maupun pandapower, sehingga bisa dites langsung. Masukannya adalah `Proyek` (dari `model.py`)
# dan kamus `hasil` dari `engine.jalankan()`.
#
# Impor: `re` (ekspresi reguler), `dataclass` dan `field` (untuk membuat kelas data ringkas),
# `escape` dari `html` (mengubah karakter `<`, `>`, `&` menjadi aman untuk HTML). `from .. import
# tema` mengimpor modul `tema.py` di folder induk (dua titik = naik satu tingkat paket). `angka` dan
# `angka_param` adalah pemformat angka bergaya Indonesia (koma desimal).
import re
from dataclasses import dataclass, field
from html import escape

from .. import tema
from ..tema import angka, angka_param

# Konstanta tampilan. `URUT_LEVEL` memberi bobot level agar bisa dibandingkan (bahaya paling berat).
# `STATUS_LEVEL` menerjemahkan level ke status yang tampil: ok/info menjadi "Aman", peringatan
# menjadi "Perlu perhatian", bahaya menjadi "Bermasalah". `IKON` memberi simbol per level.
# `_KALIMAT_ULANG` adalah awalan kalimat aliran yang sudah digambar di panel (skala tegangan, bar
# loading), sehingga tidak diulang sebagai teks. `MAKS_TEMUAN_UTAMA = 3` membatasi temuan utama yang
# langsung tampil. `JUDUL_KARTU` memetakan nama kartu ringkas ke judul yang ramah.
URUT_LEVEL = {"ok": 0, "info": 1, "peringatan": 2, "bahaya": 3}
STATUS_LEVEL = {"ok": "Aman", "info": "Aman", "peringatan": "Perlu perhatian",
                "bahaya": "Bermasalah"}
IKON = {"ok": "✔", "info": "ℹ", "peringatan": "⚠", "bahaya": "✖"}
# kalimat aliran yang sudah tergambar di panel (skala tegangan, bar loading) tidak diulang
_KALIMAT_ULANG = ("Bus dengan tegangan terendah", "Elemen paling terbebani")
MAKS_TEMUAN_UTAMA = 3
JUDUL_KARTU = {"V min": "Tegangan terendah", "Loading maks": "Loading maksimum",
               "Rugi daya": "Rugi daya", "Dari grid": "Dari grid"}

# `GLOSARIUM`: daftar tuple (istilah, penjelasan awam) untuk Bus, Tegangan (pu), Loading (%), Rugi
# daya, Grid, serta MW dan MVAr. Dipakai panel "Istilah" dan laporan HTML. Teks panjang dipecah
# dengan tanda kutip berurutan yang Python gabungkan otomatis.
GLOSARIUM = [
    ("Bus", "Titik pertemuan listrik, seperti simpang jalan tempat beban, pembangkit, "
            "dan saluran tersambung. Digambar sebagai garis tebal."),
    ("Tegangan (pu)", "Tegangan dibanding nilai normalnya. 1,000 pu berarti pas normal. "
                      "Batas aman di aplikasi ini 0,95 sampai 1,05 pu."),
    ("Loading (%)", "Seberapa penuh sebuah saluran atau trafo dibanding kemampuan "
                    "maksimumnya. Di atas 100% berarti kelebihan beban."),
    ("Rugi daya", "Daya yang hilang menjadi panas di saluran dan trafo, tidak sampai "
                  "ke pemakai."),
    ("Grid", "Sumber utama (misalnya jaringan PLN). Ia menjaga tegangan acuan dan "
             "menutup kekurangan daya."),
    ("MW dan MVAr", "MW adalah daya aktif yang benar-benar dipakai (cahaya, panas, "
                    "putaran motor). MVAr adalah daya reaktif untuk membentuk medan "
                    "magnet motor dan trafo; ia ikut memengaruhi tegangan."),
]


# `@dataclass` otomatis membuat konstruktor dan representasi untuk kelas data. `Temuan` adalah satu
# temuan analisis: `level` (ok/info/peringatan/bahaya), `judul`, `penjelasan` (apa yang terjadi),
# `saran` (apa yang bisa dilakukan, default kosong), dan `kategori`
# (tegangan/loading/rugi/balik/aman).
@dataclass
class Temuan:
    level: str          # ok | info | peringatan | bahaya
    judul: str
    penjelasan: str
    saran: str = ""
    kategori: str = ""  # tegangan | loading | rugi | balik | aman


# `Laporan` adalah hasil akhir analisis: `level`, `status`, `judul`, `ringkasan`, serta kumpulan
# data. `field(default_factory=list)` membuat list kosong baru untuk tiap objek (menghindari list
# bersama yang berbahaya). `aliran` = kalimat arah aliran daya; `temuan` = daftar `Temuan` (terparah
# di atas); `kartu` = tiga isi (judul, nilai, warna RGB); `visual` = kamus data untuk grafik di
# panel.
@dataclass
class Laporan:
    level: str
    status: str
    judul: str
    ringkasan: str
    aliran: list = field(default_factory=list)   # kalimat tentang ke mana daya mengalir
    temuan: list = field(default_factory=list)   # daftar Temuan, paling parah di atas
    kartu: list = field(default_factory=list)    # (judul, nilai, warna rgb)
    visual: dict = field(default_factory=dict)   # data untuk grafik di panel Analisis


# `_label(proyek, nid)` mengambil nama tampil sebuah komponen; jika id tak ada, mengembalikan id itu
# sendiri.
# ── pembantu ──────────────────────────────────────────────────────────────
def _label(proyek, nid):
    n = proyek.nodes.get(nid)
    return n["label"] if n else nid


# `_daya(mw)` memformat daya dalam MW dengan 2 desimal. `_satuan_rugi(kw)` memilih satuan otomatis:
# jika rugi ≥ 1000 kW ditampilkan dalam MW (3 desimal), selain itu dalam kW (1 desimal).
def _daya(mw):
    return angka(mw, 2, "MW")


def _satuan_rugi(kw):
    return angka(kw / 1000, 3, "MW") if abs(kw) >= 1000 else angka(kw, 1, "kW")


# `_saluran_di_bus(proyek, hasil, bid)` mengembalikan daftar `(nama saluran, loading)` untuk saluran
# yang menempel pada bus. Untuk tiap link bertipe `line` yang salah satu ujungnya bus ini, ambil
# hasilnya; bila ada dan loading tidak `None`, masukkan ke daftar.
def _saluran_di_bus(proyek, hasil, bid):
    """[(nama, loading)] untuk saluran yang menempel di bus ini."""
    keluar = []
    for l in proyek.links.values():
        if l["tipe"] == "line" and bid in (l["dari"], l["ke"]):
            h = hasil["line"].get(l["id"])
            if h and h["loading"] is not None:
                keluar.append((l["label"], h["loading"]))
    return keluar


# `_temuan_tegangan(...)` membuat satu `Temuan` untuk bus yang tegangannya di luar batas.
# Menghitung: `vn` tegangan nominal, `kv` = tegangan sebenarnya dalam kV (`vm * vn`), apakah ada PV
# di bus, daftar beban dan totalnya. `kritis` benar jika di luar batas kritis (`V_KRITIS_MIN/MAKS`
# dari tema) sehingga levelnya `bahaya`, kalau tidak `peringatan`. `batas` adalah teks rentang aman
# (mis. "0,95 sampai 1,05 pu").
def _temuan_tegangan(proyek, hasil, bid, vm):
    n = proyek.nodes[bid]
    vn = n["params"]["vn_kv"]
    kv = vm * vn
    ada_pv = bool(proyek.komponen_di_bus(bid, "gen"))
    beban = proyek.komponen_di_bus(bid, "load")
    total_beban = sum(b["params"]["p_mw"] for b in beban)
    kritis = vm < tema.V_KRITIS_MIN or vm > tema.V_KRITIS_MAKS
    level = "bahaya" if kritis else "peringatan"
    batas = f"{angka(tema.V_MIN, 2)} sampai {angka(tema.V_MAKS, 2)} pu"

    # Cabang tegangan terlalu rendah. Penjelasan menyebut tegangan pu, perkiraan kV, dan akibatnya
    # (lampu redup, motor menarik arus lebih besar). Daftar `sebab` dikumpulkan: beban di bus (bila
    # ada), dan saluran paling terbebani di bus itu (`max(..., key=lambda s: s[1])` mencari yang
    # loading-nya terbesar). Jika ada penyebab, digabung dengan " dan " ke kalimat. `saran` berisi
    # solusi: perbesar kabel, perpendek saluran, kurangi beban, tambah PV, naikkan tegangan sumber
    # atau atur tap trafo. Judul "Tegangan X terlalu rendah".
    if vm < tema.V_MIN:
        penjelasan = (
            f"Tegangan {n['label']} hanya {angka(vm, 3)} pu (kira-kira {angka(kv, 2)} kV "
            f"dari seharusnya {angka_param(vn)} kV), di bawah batas aman {batas}. "
            "Peralatan di bus ini bisa bekerja kurang baik, misalnya lampu meredup atau "
            "motor menarik arus lebih besar."
        )
        sebab = []
        if beban:
            sebab.append(f"beban di bus ini ({_daya(total_beban)})")
        saluran = _saluran_di_bus(proyek, hasil, bid)
        if saluran:
            nama, load = max(saluran, key=lambda s: s[1])
            sebab.append(f"saluran {nama} yang cukup terbebani ({angka(load, 0)}%)")
        if sebab:
            penjelasan += " Penyebab yang mungkin: " + " dan ".join(sebab) + "."
        saran = ("Perbesar penampang kabel atau perpendek saluran menuju bus ini, kurangi "
                 "bebannya, tambah pembangkit (misalnya PV) di dekatnya, atau naikkan "
                 "tegangan sumber / atur tap trafo.")
        judul = f"Tegangan {n['label']} terlalu rendah"
    # Cabang tegangan terlalu tinggi (`else`). Penjelasan menyebut bahaya bagi peralatan. Jika ada
    # PV di bus, ditambahkan kalimat bahwa daya PV melebihi pemakaian sekitar sehingga tegangan
    # terdorong naik (fenomena umum PV). Saran: kurangi keluaran PV, tambah beban lokal, atau
    # turunkan tegangan sumber. Baris 177 mengembalikan objek `Temuan` kategori "tegangan".
    else:
        penjelasan = (
            f"Tegangan {n['label']} mencapai {angka(vm, 3)} pu (kira-kira {angka(kv, 2)} kV "
            f"dari seharusnya {angka_param(vn)} kV), di atas batas aman {batas}. "
            "Tegangan terlalu tinggi bisa merusak peralatan."
        )
        if ada_pv:
            penjelasan += (" Di bus ini ada PV/generator: daya yang ia kirim lebih besar "
                           "dari yang dipakai beban sekitar, sehingga tegangan terdorong naik.")
        saran = ("Kurangi keluaran PV, tambah beban lokal, atau turunkan tegangan sumber / "
                 "atur tap trafo.")
        judul = f"Tegangan {n['label']} terlalu tinggi"
    return Temuan(level, judul, penjelasan, saran, "tegangan")


# `_temuan_loading(nama, jenis, loading, detail, saran)` membuat temuan untuk saluran atau trafo
# yang terlalu terbebani. Jika `loading > LOADING_KRITIS` (kelebihan beban, di atas 100 %), levelnya
# `bahaya` dengan penjelasan panas berlebih, umur pendek, dan proteksi bisa memutus aliran. Selain
# itu (mendekati penuh) levelnya `peringatan` dengan penjelasan "masih bisa bekerja tetapi hampir
# tak ada ruang". `detail` adalah tambahan teks khusus (mis. arus), `jenis` "Line" atau "Trafo".
def _temuan_loading(nama, jenis, loading, detail, saran):
    if loading > tema.LOADING_KRITIS:
        return Temuan(
            "bahaya", f"{jenis} {nama} kelebihan beban",
            f"{jenis} {nama} dibebani {angka(loading, 0)}% dari kemampuannya{detail}. "
            "Di atas 100% peralatan menjadi terlalu panas, umurnya memendek, dan "
            "proteksi bisa memutus aliran listrik.",
            saran, "loading")
    return Temuan(
        "peringatan", f"{jenis} {nama} hampir penuh",
        f"{jenis} {nama} dibebani {angka(loading, 0)}% dari kemampuannya{detail}. "
        "Masih bisa bekerja, tetapi hampir tidak ada ruang jika beban bertambah.",
        saran, "loading")


# `kunci_alami(nama)` membuat kunci urut alami: "Line 2" muncul sebelum "Line 10".
# `re.split(r"(\d+)", teks)` memecah teks menjadi bagian teks dan bagian angka secara bergantian
# (tanda kurung menangkap angka). Pada indeks ganjil (`i % 2`) bagian adalah angka dan diubah `int`;
# sisanya teks diubah `casefold()` (huruf kecil, tidak peka kapital). Daftar ini dipakai sebagai
# kunci `sorted`.
# ── urutan tampilan ───────────────────────────────────────────────────────
def kunci_alami(nama):
    """Kunci urut yang membaca angka sebagai angka: Line 2 sebelum Line 10."""
    return [int(b) if i % 2 else b.casefold()
            for i, b in enumerate(re.split(r"(\d+)", str(nama)))]


# `urutan_bus(proyek)` mengurutkan bus mengikuti jalur daya dari Grid, hasilnya `[(id_bus,
# id_bus_sebelumnya)]`. Fungsi dalam `urut(ids)` mengurutkan id bus menurut nomor label. Baris 228:
# `tetangga` kamus bus ke himpunan tetangga. Baris 229-231: `pasangan` = ujung tiap saluran,
# ditambah pasangan bus yang dihubungkan tiap trafo. Baris 232-236: untuk tiap pasangan berisi dua
# bus, tambahkan hubungan dua arah.
def urutan_bus(proyek):
    """Urutan bus mengikuti jalur daya dari Grid: [(id_bus, id_bus_sebelumnya)].

    Penelusuran mulai dari bus yang tersambung ke Grid, lewat saluran dan trafo. Tiap
    cabang ditelusuri sampai ujung sebelum pindah ke cabang berikutnya; di titik cabang,
    bus bernomor kecil didahulukan. id_bus_sebelumnya bernilai None untuk bus awal (dan
    bus yang tidak terhubung ke sumber, yang ditaruh paling akhir).
    """
    def urut(ids):
        return sorted(ids, key=lambda i: kunci_alami(proyek.nodes[i]["label"]))

    tetangga = {nid: set() for nid, n in proyek.nodes.items() if n["tipe"] == "bus"}
    pasangan = [(l["dari"], l["ke"]) for l in proyek.links.values() if l["tipe"] == "line"]
    pasangan += [tuple(proyek.bus_terhubung(nid)) for nid, n in proyek.nodes.items()
                 if n["tipe"] == "trafo"]
    for p in pasangan:
        if len(p) == 2:
            a, b = p
            tetangga[a].add(b)
            tetangga[b].add(a)

    # Baris 245-248: kumpulkan bus sumber, yaitu bus tempat tiap Grid tersambung (grid diurut
    # menurut nama). Baris 250-261 menelusuri graf dengan tumpukan (DFS, depth-first): mulai dari
    # tiap `awal` (bus sumber lalu semua bus lain agar yang terputus tetap tercantum paling akhir).
    # Ambil bus dari tumpukan, lewati bila sudah dikunjungi, catat `(bus, induk)`, lalu tambahkan
    # tetangga yang belum dikunjungi. Daftar dibalik (`reversed`) supaya bus bernomor kecil keluar
    # lebih dulu dari tumpukan. Satu cabang ditelusuri sampai ujung sebelum pindah ke cabang
    # berikutnya.
    sumber = []
    grids = [n for n in proyek.nodes.values() if n["tipe"] == "grid"]
    for g in sorted(grids, key=lambda n: kunci_alami(n["label"])):
        sumber += proyek.bus_terhubung(g["id"])

    hasil, sudah = [], set()
    for awal in sumber + urut(tetangga):
        tumpukan = [(awal, None)]
        while tumpukan:
            bid, induk = tumpukan.pop()
            if bid in sudah:
                continue
            sudah.add(bid)
            hasil.append((bid, induk))
            # dibalik supaya yang bernomor kecil diambil lebih dulu dari tumpukan
            tumpukan.extend((t, bid) for t in reversed(urut(tetangga[bid] - sudah)))
    return hasil


# `urutan_cabang(proyek, hasil)` mengembalikan `[(nama, jenis, hasil_elemen)]`: saluran dulu lalu
# trafo, masing-masing urut nomor. Loop luar mengulang dua pasangan (kunci hasil, nama jenis, sumber
# data). Baris 273 membuat baris untuk tiap elemen yang ada di model (`if i in sumber`); baris 274
# mengurutkannya dengan `kunci_alami` dan menambahkan ke `keluar`.
def urutan_cabang(proyek, hasil):
    """Saluran lalu trafo, masing-masing urut nomor: [(nama, jenis, hasil_elemen)]."""
    keluar = []
    for kunci, jenis, sumber in (("line", "Line", proyek.links),
                                 ("trafo", "Trafo", proyek.nodes)):
        baris = [(sumber[i]["label"], jenis, h) for i, h in hasil[kunci].items() if i in sumber]
        keluar += sorted(baris, key=lambda b: kunci_alami(b[0]))
    return keluar


# `analisis(proyek, hasil)` adalah fungsi utama modul: mengubah angka menjadi `Laporan`. `r` = kamus
# ringkasan, `temuan` = daftar kosong. Baris 290-293: untuk tiap bus yang ada di model, tegangannya
# tidak `None`, dan tidak berada di rentang `V_MIN..V_MAKS` (chained comparison dibalik dengan
# `not`), dibuat temuan lewat `_temuan_tegangan`. Garis miring terbalik `\` menyambung baris kondisi
# yang panjang.
# ── analisis utama ────────────────────────────────────────────────────────
def analisis(proyek, hasil):
    """Ubah angka hasil power flow menjadi Laporan yang mudah dibaca orang awam."""
    r = hasil["ringkas"]
    temuan = []

    # tegangan bus
    for bid, h in hasil["bus"].items():
        if bid in proyek.nodes and h["vm"] is not None \
                and not (tema.V_MIN <= h["vm"] <= tema.V_MAKS):
            temuan.append(_temuan_tegangan(proyek, hasil, bid, h["vm"]))

    # Pemeriksaan saluran. Lewati bila link tidak ada di model, loading `None`, atau loading tidak
    # lebih dari `LOADING_WASPADA` (batas waspada, 80 %). `detail` berisi teks arus (A) bila
    # tersedia: `i_ka * 1000` mengubah kA ke A dan `angka_param(..., kali=1000)` memformat batas
    # arus maksimum. Lalu dibuat temuan loading dengan saran: kabel lebih besar, saluran paralel,
    # atau kurangi beban.
    # saluran
    for lid, h in hasil["line"].items():
        l = proyek.links.get(lid)
        if l is None or h["loading"] is None or h["loading"] <= tema.LOADING_WASPADA:
            continue
        detail = ""
        if h.get("i_ka") is not None:
            detail = (f" (arus {angka(h['i_ka'] * 1000, 0)} A dari batas "
                      f"{angka_param(l['params']['max_i_ka'], kali=1000)} A)")
        temuan.append(_temuan_loading(
            l["label"], "Saluran", h["loading"], detail,
            "Pakai kabel berpenampang lebih besar (batas arus lebih tinggi), tambah "
            "saluran paralel, atau kurangi beban yang dilewati saluran ini."))

    # Pemeriksaan trafo dengan pola sama. `detail` memuat kapasitas dalam MVA; sarannya: trafo lebih
    # besar, trafo paralel, atau pindahkan beban ke penyulang lain.
    # trafo
    for tid, h in hasil["trafo"].items():
        n = proyek.nodes.get(tid)
        if n is None or h["loading"] is None or h["loading"] <= tema.LOADING_WASPADA:
            continue
        detail = f" (kapasitas {angka_param(n['params']['sn_mva'])} MVA)"
        temuan.append(_temuan_loading(
            n["label"], "Trafo", h["loading"], detail,
            "Gunakan trafo berkapasitas lebih besar, pasang trafo paralel, atau "
            "pindahkan sebagian beban ke penyulang lain."))

    # Pemeriksaan rugi daya. Jika rugi lebih dari 5 % dari pembangkitan dibuat temuan; level
    # `bahaya` bila lebih dari 10 %, selain itu `peringatan`. Penjelasan menyebut persen dan jumlah
    # rugi (via `_satuan_rugi`). Saran: perpendek atau perbesar saluran, atau dekatkan pembangkit ke
    # beban.
    # rugi daya
    persen = r["rugi_persen"]
    if persen > 5:
        temuan.append(Temuan(
            "bahaya" if persen > 10 else "peringatan",
            "Rugi daya tinggi",
            f"Sekitar {angka(persen, 1)}% daya yang dibangkitkan "
            f"({_satuan_rugi(r['rugi_total_kw'])}) habis menjadi panas di saluran dan "
            "trafo. Itu energi yang dibayar tetapi tidak dinikmati pemakai.",
            "Perpendek atau perbesar penampang saluran, atau tempatkan pembangkit lebih "
            "dekat ke beban untuk memperpendek jarak aliran daya.",
            "rugi"))

    # Pemeriksaan daya balik. Jika daya dari grid negatif (`< -0.001`, ambang kecil menghindari
    # derau), berarti PV menghasilkan lebih banyak dari beban dan kelebihannya diekspor ke grid.
    # Dibuat temuan level `info` dengan saran memastikan ekspor diizinkan dan mengawasi tegangan bus
    # PV.
    # daya mengalir balik ke grid
    if r["grid_mw"] < -0.001:
        temuan.append(Temuan(
            "info", "Daya mengalir balik ke grid",
            f"PV/generator menghasilkan {_daya(r['gen_mw'])}, lebih besar dari beban "
            f"{_daya(r['beban_mw'])}. Kelebihannya ({_daya(-r['grid_mw'])}) diekspor ke grid.",
            "Pastikan pengelola grid mengizinkan ekspor daya, dan perhatikan tegangan di "
            "bus tempat PV terpasang karena cenderung naik.",
            "balik"))

    # Jika tidak ada temuan sama sekali, ditambahkan satu temuan `ok` "Semua dalam batas aman" yang
    # menyebut rentang tegangan dan batas loading.
    if not temuan:
        temuan.append(Temuan(
            "ok", "Semua dalam batas aman",
            f"Tegangan semua bus berada di antara {angka(tema.V_MIN, 2)} dan "
            f"{angka(tema.V_MAKS, 2)} pu, dan tidak ada saluran atau trafo yang melewati "
            f"{angka(tema.LOADING_WASPADA, 0)}% kemampuannya.",
            "", "aman"))

    # Mengurutkan temuan dari terparah (`-URUT_LEVEL[...]` membuat urut menurun). `level` laporan =
    # level tertinggi di antara temuan (`max` dengan `key`).
    temuan.sort(key=lambda t: -URUT_LEVEL[t.level])
    level = max((t.level for t in temuan), key=lambda x: URUT_LEVEL[x])

    # Membuat judul satu baris. Menghitung: `n_v` jumlah temuan tegangan; `n_lebih` jumlah loading
    # level bahaya (kelebihan beban); `n_penuh` jumlah loading level peringatan (hampir penuh).
    # `sum(kondisi for ...)` menjumlahkan `True` sebagai 1. Bagian teks disusun hanya untuk yang
    # ada, ditambah "rugi daya tinggi" bila ada temuan rugi, lalu digabung dengan "; ". Bila tidak
    # ada bagian, dipakai judul aman.
    # judul satu baris, gaya "1 bus di luar batas tegangan"
    n_v = sum(t.kategori == "tegangan" for t in temuan)
    n_lebih = sum(t.kategori == "loading" and t.level == "bahaya" for t in temuan)
    n_penuh = sum(t.kategori == "loading" and t.level == "peringatan" for t in temuan)
    bagian = []
    if n_v:
        bagian.append(f"{n_v} bus di luar batas tegangan")
    if n_lebih:
        bagian.append(f"{n_lebih} elemen kelebihan beban")
    if n_penuh:
        bagian.append(f"{n_penuh} elemen hampir penuh")
    if any(t.kategori == "rugi" for t in temuan):
        bagian.append("rugi daya tinggi")
    judul = "; ".join(bagian) if bagian else "Semua bus dan saluran dalam batas aman"

    # Membangun dan mengembalikan objek `Laporan`: level, status (diterjemahkan lewat
    # `STATUS_LEVEL`), judul, ringkasan, kalimat aliran, daftar temuan, kartu ringkas, dan data
    # visual untuk grafik.
    aliran = _aliran(proyek, hasil)
    return Laporan(
        level=level,
        status=STATUS_LEVEL[level],
        judul=judul,
        ringkasan=_ringkasan(proyek, hasil),
        aliran=aliran,
        temuan=temuan,
        kartu=_kartu_ringkas(hasil),
        visual=_visual(proyek, hasil, aliran),
    )


# `_visual(proyek, hasil, aliran)` menyiapkan data mentah grafik. `bus` = daftar `(nama, tegangan)`
# dengan urutan mengikuti `urutan_bus` (jalur daya dari grid); `elemen` = daftar `(nama, loading)`
# dari `urutan_cabang`. Kamus yang dikembalikan juga memuat neraca daya (grid, PV, beban, rugi) dan
# `aliran_inti`: kalimat aliran yang tidak diawali salah satu `_KALIMAT_ULANG` (`startswith`
# menerima tuple), supaya tidak mengulang yang sudah ada di grafik.
def _visual(proyek, hasil, aliran):
    """Data mentah untuk grafik: tegangan tiap bus, loading tiap elemen, neraca daya.

    `aliran_inti` hanya memuat kalimat yang belum terwakili grafik lain.
    """
    r = hasil["ringkas"]
    bus = [(proyek.nodes[bid]["label"], hasil["bus"][bid]["vm"])
           for bid, _induk in urutan_bus(proyek)
           if bid in hasil["bus"] and hasil["bus"][bid]["vm"] is not None]
    elemen = [(nama, h["loading"]) for nama, _jenis, h in urutan_cabang(proyek, hasil)
              if h["loading"] is not None]
    return {
        "bus": bus,
        "elemen": elemen,
        "grid_mw": r["grid_mw"],
        "gen_mw": r["gen_mw"],
        "beban_mw": r["beban_mw"],
        "rugi_kw": r["rugi_total_kw"],
        "aliran_inti": [b for b in aliran if not b.startswith(_KALIMAT_ULANG)],
    }


# `_ringkasan` menyusun dua kalimat: "Jaringan ini terdiri dari ..." (memakai
# `Proyek.ringkas_teks()`) dan total pemakaian beban. Digabung dengan spasi.
def _ringkasan(proyek, hasil):
    r = hasil["ringkas"]
    kalimat = [f"Jaringan ini terdiri dari {proyek.ringkas_teks()}."]
    kalimat.append(f"Beban memakai total {_daya(r['beban_mw'])}.")
    return " ".join(kalimat)


# `_aliran` membuat cerita aliran daya berupa daftar kalimat. Jika daya grid ≥ 0, "Grid menyuplai X
# MW"; jika negatif "Grid menerima X MW (kelebihan daya PV)". `pembangkitan` = grid + PV. Bila PV
# ada, dihitung porsinya (dijaga agar tidak membagi nol). Lalu kalimat beban dan kalimat rugi
# (jumlah dan persen), yang disebut "hilang sebagai panas".
def _aliran(proyek, hasil):
    """Cerita: dari mana daya datang, ke mana perginya, berapa yang hilang."""
    r = hasil["ringkas"]
    baris = []
    if r["grid_mw"] >= 0:
        baris.append(f"Grid menyuplai {_daya(r['grid_mw'])}.")
    else:
        baris.append(f"Grid menerima {_daya(-r['grid_mw'])} dari jaringan (kelebihan daya PV).")
    pembangkitan = r["grid_mw"] + r["gen_mw"]
    if r["gen_mw"] > 0:
        porsi = r["gen_mw"] / pembangkitan * 100 if pembangkitan > 1e-9 else 0.0
        baris.append(f"PV/generator menyuplai {_daya(r['gen_mw'])} "
                     f"({angka(porsi, 0)}% dari total pembangkitan).")
    baris.append(f"Beban memakai {_daya(r['beban_mw'])}.")
    baris.append(f"Sisanya, {_satuan_rugi(r['rugi_total_kw'])} "
                 f"({angka(r['rugi_persen'], 1)}%), hilang sebagai panas di saluran dan trafo.")

    # Menambah dua kalimat sorotan. (1) Bus tegangan terendah: dari daftar pasangan `(vm, id)`
    # dipakai `min(vm)` yang otomatis membandingkan elemen pertama (tegangan). (2) Elemen paling
    # terbebani: gabungan loading saluran dan trafo `(loading, nama)`, diambil `max`. Kedua kalimat
    # ini diawali teks yang terdaftar di `_KALIMAT_ULANG`. Mengembalikan daftar `baris`.
    vm = [(h["vm"], bid) for bid, h in hasil["bus"].items()
          if h["vm"] is not None and bid in proyek.nodes]
    if vm:
        v, bid = min(vm)
        baris.append(f"Bus dengan tegangan terendah: {_label(proyek, bid)} "
                     f"({angka(v, 3)} pu).")
    beban = []
    for lid, h in hasil["line"].items():
        if h["loading"] is not None and lid in proyek.links:
            beban.append((h["loading"], proyek.links[lid]["label"]))
    for tid, h in hasil["trafo"].items():
        if h["loading"] is not None and tid in proyek.nodes:
            beban.append((h["loading"], proyek.nodes[tid]["label"]))
    if beban:
        load, nama = max(beban)
        baris.append(f"Elemen paling terbebani: {nama} ({angka(load, 0)}%).")
    return baris


# `_kartu_ringkas(hasil)` membuat empat kartu angka untuk panel: tiap kartu tuple `(judul, nilai
# terformat, warna)`. V min diberi warna dari `tema.warna_tegangan` (atau abu bila `None`), Loading
# maks diberi `warna_loading`, sedangkan Rugi daya dan Dari grid tanpa warna (`None`).
def _kartu_ringkas(hasil):
    r = hasil["ringkas"]
    vmin = r["vmin"]
    return [
        ("V min", angka(vmin, 3, "pu"),
         tema.warna_tegangan(vmin) if vmin is not None else tema.warna("abu")),
        ("Loading maks", angka(r["loading_maks"], 0, "%"),
         tema.warna_loading(r["loading_maks"])),
        ("Rugi daya", _satuan_rugi(r["rugi_total_kw"]), None),
        ("Dari grid", angka(r["grid_mw"], 2, "MW"), None),
    ]


# `kartu_komponen(proyek, jenis, id_, hasil)` membuat kartu angka kecil untuk komponen yang dipilih
# di panel Properti. `jenis` bernilai "node" atau "link". Bila belum ada hasil (belum Run),
# kembalikan daftar kosong.
# ── penjelasan per komponen (panel Properti) ──────────────────────────────
def kartu_komponen(proyek, jenis, id_, hasil):
    """Kartu angka kecil untuk komponen terpilih: [(judul, nilai, warna)]."""
    if not hasil:
        return []
    # Untuk node: ambil node (kosong bila tidak ada). Jika bus dan ada hasilnya dan tegangan bukan
    # `None`, kembalikan dua kartu: Tegangan (pu, berwarna sesuai status) dan Sudut (derajat).
    if jenis == "node":
        n = proyek.nodes.get(id_)
        if n is None:
            return []
        t = n["tipe"]
        if t == "bus" and id_ in hasil["bus"]:
            h = hasil["bus"][id_]
            if h["vm"] is None:
                return []
            return [("Tegangan", angka(h["vm"], 3, "pu"), tema.warna_tegangan(h["vm"])),
                    ("Sudut", angka(h["va"], 1, "°"), None)]
        # Trafo: kartu Loading (bila ada, berwarna) dan Rugi (kW). Grid atau PV (`hasil[t]` memakai
        # tipe sebagai kunci kamus): kartu daya aktif dan reaktif dengan 3 desimal.
        if t == "trafo" and id_ in hasil["trafo"]:
            h = hasil["trafo"][id_]
            k = []
            if h["loading"] is not None:
                k.append(("Loading", angka(h["loading"], 1, "%"),
                          tema.warna_loading(h["loading"])))
            k.append(("Rugi", angka(h["rugi_kw"], 2, "kW"), None))
            return k
        if t in ("grid", "gen") and id_ in hasil[t]:
            h = hasil[t][id_]
            return [("Daya aktif", angka(h["p_mw"], 3, "MW"), None),
                    ("Daya reaktif", angka(h["q_mvar"], 3, "MVAr"), None)]
    # Untuk link (`else`): bila saluran (`line`) dan ada hasilnya, kartu Loading dan Rugi seperti
    # trafo. Selain itu daftar kosong.
    else:
        l = proyek.links.get(id_)
        if l is not None and l["tipe"] == "line" and id_ in hasil["line"]:
            h = hasil["line"][id_]
            k = []
            if h["loading"] is not None:
                k.append(("Loading", angka(h["loading"], 1, "%"),
                          tema.warna_loading(h["loading"])))
            k.append(("Rugi", angka(h["rugi_kw"], 2, "kW"), None))
            return k
    return []


# `jelaskan(proyek, jenis, id_, hasil)` menghasilkan penjelasan singkat komponen terpilih: daftar
# `(teks, level)` dengan `level=None` untuk teks netral. Awal fungsi menyiapkan `keluar` dan, untuk
# node, mengambil tipe dan parameter.
def jelaskan(proyek, jenis, id_, hasil):
    """Penjelasan singkat komponen terpilih: [(teks, level)]. level None = netral."""
    keluar = []
    if jenis == "node":
        n = proyek.nodes.get(id_)
        if n is None:
            return keluar
        t, p = n["tipe"], n["params"]
        # Bus: kalimat definisi bus (netral). Jika ada hasil tegangan, dihitung kV sebenarnya dan
        # dipilih salah satu dari tiga kalimat: terlalu rendah (`peringatan`), terlalu tinggi
        # (`peringatan`), atau masih aman (`ok`). Ditambahkan kalimat tentang arti sudut tegangan
        # (selisih fase terhadap sumber; makin negatif biasanya makin jauh atau berat dibebani).
        # `hasil.get("bus", {}).get(id_) if hasil else None` adalah akses aman bertingkat.
        if t == "bus":
            keluar.append(("Bus adalah titik pertemuan listrik tempat komponen lain "
                           "tersambung.", None))
            h = hasil.get("bus", {}).get(id_) if hasil else None
            if h and h["vm"] is not None:
                kv = h["vm"] * p["vn_kv"]
                if h["vm"] < tema.V_MIN:
                    keluar.append((f"Tegangan {angka(h['vm'], 3)} pu (≈ {angka(kv, 2)} kV "
                                   f"dari {angka_param(p['vn_kv'])} kV) terlalu rendah.", "peringatan"))
                elif h["vm"] > tema.V_MAKS:
                    keluar.append((f"Tegangan {angka(h['vm'], 3)} pu (≈ {angka(kv, 2)} kV "
                                   f"dari {angka_param(p['vn_kv'])} kV) terlalu tinggi.", "peringatan"))
                else:
                    keluar.append((f"Tegangan {angka(h['vm'], 3)} pu (≈ {angka(kv, 2)} kV "
                                   f"dari {angka_param(p['vn_kv'])} kV) masih aman.", "ok"))
                keluar.append(("Sudut tegangan menunjukkan selisih fase terhadap sumber; "
                               "makin negatif biasanya makin jauh atau makin berat "
                               "dibebani.", None))
        # Grid: kalimat peran sumber utama, lalu bila ada hasil dijelaskan apakah grid menyuplai
        # atau menerima daya. Beban: kalimat P dan Q yang diatur. PV: kalimat bahwa ia memasok daya
        # ke bus, mengurangi ambilan dari grid tetapi bisa menaikkan tegangan.
        elif t == "grid":
            keluar.append(("Grid adalah sumber utama yang menjaga tegangan acuan dan "
                           "menutup kekurangan daya.", None))
            h = hasil.get("grid", {}).get(id_) if hasil else None
            if h and h["p_mw"] is not None:
                if h["p_mw"] >= 0:
                    keluar.append((f"Saat ini grid menyuplai {_daya(h['p_mw'])} ke jaringan.", None))
                else:
                    keluar.append((f"Saat ini grid menerima {_daya(-h['p_mw'])} dari jaringan.", None))
        elif t == "load":
            keluar.append((f"Beban memakai {_daya(p['p_mw'])} daya aktif dan "
                           f"{angka(p['q_mvar'], 2, 'MVAr')} daya reaktif.", None))
        elif t == "gen":
            keluar.append((f"PV/generator memasok {_daya(p['p_mw'])} ke bus tempatnya "
                           "terpasang. Daya ini mengurangi yang harus diambil dari grid, "
                           "tetapi bisa menaikkan tegangan.", None))
        # Trafo: kalimat fungsi trafo, lalu status berdasarkan loading: di atas `LOADING_KRITIS` =
        # "kelebihan beban" (`bahaya`), di atas `LOADING_WASPADA` = "hampir penuh" (`peringatan`),
        # selain itu "masih aman" (`ok`).
        elif t == "trafo":
            keluar.append(("Trafo mengubah tegangan antara dua bus, misalnya dari 110 kV "
                           "ke 20 kV. Loading menunjukkan seberapa penuh kapasitasnya.", None))
            h = hasil.get("trafo", {}).get(id_) if hasil else None
            if h and h["loading"] is not None:
                if h["loading"] > tema.LOADING_KRITIS:
                    keluar.append(("Trafo kelebihan beban.", "bahaya"))
                elif h["loading"] > tema.LOADING_WASPADA:
                    keluar.append(("Trafo hampir penuh.", "peringatan"))
                else:
                    keluar.append(("Beban trafo masih aman.", "ok"))
    # Untuk link (`else`): bila `sambung`, kalimat bahwa ia tak punya parameter. Bila saluran:
    # kalimat bahwa makin panjang atau besar R, makin besar tegangan turun dan rugi. Jika ada hasil,
    # status sama seperti trafo, dengan tambahan teks arus (`arus`). Baris 647-648: jika `hasil`
    # kosong, ditambahkan petunjuk "Tekan Run (F5)". Baris 649 mengembalikan `keluar`.
    else:
        l = proyek.links.get(id_)
        if l is None:
            return keluar
        if l["tipe"] == "sambung":
            keluar.append(("Sambungan komponen ke bus. Tidak punya parameter sendiri.", None))
        else:
            keluar.append(("Saluran menghubungkan dua bus. Makin panjang atau makin besar "
                           "R-nya, makin besar tegangan turun dan rugi dayanya.", None))
            h = hasil.get("line", {}).get(id_) if hasil else None
            if h and h["loading"] is not None:
                arus = ""
                if h.get("i_ka") is not None:
                    arus = (f" (arus {angka(h['i_ka'] * 1000, 0)} A dari batas "
                            f"{angka_param(l['params']['max_i_ka'], kali=1000)} A)")
                if h["loading"] > tema.LOADING_KRITIS:
                    keluar.append((f"Kelebihan beban{arus}.", "bahaya"))
                elif h["loading"] > tema.LOADING_WASPADA:
                    keluar.append((f"Hampir penuh{arus}.", "peringatan"))
                else:
                    keluar.append((f"Beban saluran masih aman{arus}.", "ok"))
    if not hasil:
        keluar.append(("Tekan Run (F5) untuk melihat hasilnya.", None))
    return keluar


# `_palet(terang)` memilih palet warna: `tema.TERANG` bila diminta terang, jika tidak palet aktif
# `tema.P`. Komentar: berkas ekspor selalu memakai palet terang agar enak dicetak.
# ── tampilan HTML dan teks ────────────────────────────────────────────────
def _palet(terang):
    """Berkas ekspor selalu memakai palet terang agar enak dicetak."""
    return tema.TERANG if terang else tema.P


# `html_istilah(terang, judul)` menghasilkan potongan HTML glosarium untuk panel "Istilah". `pal` =
# palet warna; `redup` = warna abu untuk teks penjelasan (diubah ke kode hex). `isi` menggabungkan
# satu paragraf per istilah: nama dicetak tebal (`<b>`) dan penjelasan berwarna redup. `escape(...)`
# mencegah karakter khusus HTML merusak tampilan. `kepala` adalah judul "Istilah singkat" bila
# `judul=True`.
def html_istilah(terang=False, judul=True):
    pal = _palet(terang)
    redup = tema.hex_warna(pal["redup"])
    isi = "".join(
        f"<p style='margin:4px 0'><b>{escape(k)}</b>: "
        f"<span style='color:{redup}'>{escape(v)}</span></p>"
        for k, v in GLOSARIUM)
    kepala = "<h3 style='margin-top:18px'>Istilah singkat</h3>" if judul else ""
    return f"{kepala}{isi}"


# Komentar penjelas CSS laporan: warna datang dari variabel CSS di `:root` (diisi oleh `ke_html`),
# desain minimalis (permukaan netral, garis tipis, warna hanya untuk status dan satu aksen), dan
# memakai font yang sama dengan aplikasi.
#
# `_CSS_LAPORAN` adalah string besar berisi CSS (aturan tampilan HTML). Aturan `*` menyamakan model
# kotak dan menjaga warna tetap saat dicetak. `body` memakai variabel `var(--halaman)` dkk.
# `.lembar` = kertas laporan berlebar maksimum 920 px dengan garis aksen di atas. `header` dan
# `.atas` mengatur kepala laporan (logo, nama merek, label "Power flow"). `h1` = judul besar.
#
# `.meta` = baris info proyek/waktu. `main` = isi utama. `.status` dan `.tag` = pita status berwarna
# (memakai variabel `--warna` yang diisi per elemen). `.ringkasan` = kalimat ringkasan. `.angka`
# memakai CSS Grid empat kolom untuk empat kartu angka, `.kartu` = tiap kartu (angka besar bergaya
# mono).
#
# `h2` = judul bagian bernomor otomatis memakai CSS counter (`counter-increment`, `::before`
# menampilkan 01, 02, ...). `figure` = bingkai gambar diagram. `.baris`, `.batang`, `.batang i`,
# `.batang em` = batang neraca daya (segmen berwarna proporsional dengan angka persen di dalamnya).
#
# `.kunci` = legenda warna neraca. `.catatan` = daftar kalimat dengan garis kecil sebagai penanda.
# Aturan `table`, `th`, `td`, `tr`, `.num`, `.nama` mengatur tabel tegangan dan loading (angka rata
# kanan dengan font mono; `break-inside: avoid` mencegah baris terpotong saat dicetak).
#
# `.sumbu` dan `.skala` menggambar skala horizontal di tiap baris tabel: zona berwarna (`.z`), isi
# batang (`.isi`), dan penanda posisi tegangan (`.tanda`). `.chip` = label status kecil berwarna.
#
# `.temuan`, `.kepala`, `.saran` = kartu temuan dengan bagian saran terpisah garis. `dl`, `dt`, `dd`
# = glosarium (daftar definisi dua kolom). `footer` = kaki laporan.
#
# Aturan responsif dan cetak. `@media (max-width: 640px)` merapikan tampilan ponsel (kartu angka
# jadi dua kolom, skala disembunyikan). `@page { size: A4; margin: 12mm }` mengatur kertas cetak.
# `@media print` menghapus bingkai dan memperkecil font agar hasil cetak bersih. Penutup `"""`
# mengakhiri string.
# CSS laporan. Warna datang dari variabel di :root (lihat ke_html). Prinsipnya minimalis:
# permukaan netral, garis tipis, dan warna hanya untuk status (aman, waspada, bahaya) serta
# satu aksen kecil. Font sama dengan aplikasi dan memakai font yang terpasang.
_CSS_LAPORAN = """
* { box-sizing: border-box; margin: 0; padding: 0;
    -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { background: var(--halaman); color: var(--teks); font-family: var(--huruf);
       font-size: 14px; line-height: 1.55; padding: 28px 16px; }
.lembar { max-width: 920px; margin: 0 auto; background: var(--kertas);
          border: 1px solid var(--garis); border-top: 3px solid var(--aksen);
          border-radius: 3px; overflow: hidden; counter-reset: bagian; }
header { padding: 22px 32px 20px; border-bottom: 1px solid var(--garis); }
.atas { display: flex; align-items: center; gap: 12px; }
.logo { flex: none; }
.merek { font-size: 14px; font-weight: 600; }
.jenis { margin-left: auto; font-family: var(--huruf-angka); font-size: 11px;
         letter-spacing: .12em; text-transform: uppercase; color: var(--redup);
         border: 1px solid var(--garis); border-radius: 2px; padding: 3px 8px; }
h1 { font-size: 24px; font-weight: 600; line-height: 1.25; margin-top: 20px;
     overflow-wrap: anywhere; }
.meta { display: flex; flex-wrap: wrap; gap: 4px 28px; margin-top: 8px; font-size: 12px;
        color: var(--redup); }
.meta b { color: var(--teks); font-weight: 500; font-family: var(--huruf-angka); }
main { padding: 22px 32px 30px; }
.status { display: flex; align-items: center; gap: 14px; border: 1px solid var(--garis);
          background: var(--tipis); padding: 11px 16px; }
.status .isi { font-weight: 600; }
.tag { display: inline-block; color: var(--warna); border: 1px solid var(--warna);
       background: var(--tipis);
       font-family: var(--huruf-angka); font-size: 10.5px; letter-spacing: .08em;
       text-transform: uppercase; padding: 1px 7px; border-radius: 2px; white-space: nowrap; }
.ringkasan { color: var(--redup); margin-top: 12px; }
.angka { display: grid; grid-template-columns: repeat(4, 1fr); border: 1px solid var(--garis);
         margin-top: 16px; }
.kartu { padding: 12px 16px; border-left: 1px solid var(--garis); }
.kartu:first-child { border-left: none; }
.kartu small { display: flex; align-items: center; gap: 7px; color: var(--redup);
               font-size: 11px; letter-spacing: .06em; text-transform: uppercase; }
.kartu small i { display: inline-block; width: 7px; height: 7px; flex: none; }
.kartu b { display: block; font-family: var(--huruf-angka); font-size: 21px; font-weight: 600;
           white-space: nowrap; margin-top: 3px; }
h2 { display: flex; align-items: baseline; gap: 10px; counter-increment: bagian;
     font-size: 12px; font-weight: 600; letter-spacing: .1em; text-transform: uppercase;
     border-bottom: 1px solid var(--garis); padding-bottom: 7px; margin: 32px 0 14px;
     break-after: avoid; }
h2::before { content: counter(bagian, decimal-leading-zero); color: var(--aksen);
             font-family: var(--huruf-angka); font-weight: 500; }
figure { border: 1px solid var(--garis); background: #fff; padding: 12px;
         break-inside: avoid; }
figure img { display: block; max-width: 100%; height: auto; margin: 0 auto; }
figcaption { color: var(--redup); font-size: 12px; margin-top: 8px; }
.baris { display: grid; grid-template-columns: 130px 1fr 96px; gap: 12px;
         align-items: center; margin-bottom: 8px; }
.baris .tajuk { color: var(--redup); font-size: 12px; }
.baris .jumlah { font-family: var(--huruf-angka); text-align: right; }
.batang { display: flex; height: 24px; background: var(--kartu); border: 1px solid var(--garis); }
.batang i { display: flex; align-items: center; justify-content: center; height: 100%;
            border-right: 2px solid var(--kertas); overflow: hidden; }
.batang i:last-child { border-right: none; }
.batang em { font-style: normal; font-family: var(--huruf-angka); font-size: 11px; color: #fff; }
.kunci { list-style: none; display: flex; flex-wrap: wrap; gap: 4px 22px; margin-top: 12px;
         font-size: 12px; color: var(--redup); }
.kunci li { display: flex; align-items: center; gap: 7px; }
.kunci i { display: inline-block; width: 8px; height: 8px; }
.kunci b { font-family: var(--huruf-angka); color: var(--teks); font-weight: 500; }
.catatan { list-style: none; margin-top: 12px; }
.catatan li { position: relative; padding: 3px 0 3px 16px; }
.catatan li::before { content: ""; position: absolute; left: 2px; top: 1.05em; width: 7px;
                      height: 1px; background: var(--redup); }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; font-size: 11px; font-weight: 600; letter-spacing: .08em;
     text-transform: uppercase; color: var(--redup); border-bottom: 1px solid var(--garis);
     padding: 6px 12px 6px 0; }
td { padding: 8px 12px 8px 0; border-bottom: 1px solid var(--garis); vertical-align: middle; }
tr { break-inside: avoid; }
th.num, td.num { text-align: right; font-family: var(--huruf-angka); white-space: nowrap; }
th.num { font-family: var(--huruf); }
td.nama { font-weight: 600; }
td.skala-sel { width: 38%; }
th.skala-sel { padding-bottom: 4px; }
.sumbu { position: relative; height: 12px; font-family: var(--huruf-angka); font-size: 10px;
         font-weight: 400; letter-spacing: 0; text-transform: none; }
.sumbu span { position: absolute; top: 0; transform: translateX(-50%); white-space: nowrap; }
.sumbu span:first-child { transform: none; }
.sumbu span:last-child { transform: translateX(-100%); }
.skala { position: relative; height: 14px; background: var(--kartu); border: 1px solid var(--garis); }
.skala .z { position: absolute; top: 0; bottom: 0; }
.skala .isi { position: absolute; top: 3px; bottom: 3px; left: 0; }
.skala .tanda { position: absolute; top: -5px; bottom: -5px; width: 7px; margin-left: -3px;
                border: 2px solid var(--kertas); border-radius: 1px; }
.chip { display: inline-block; padding: 1px 9px; border-radius: 2px; font-size: 12px;
        font-weight: 600; color: var(--warna); background: var(--tipis); white-space: nowrap; }
.temuan { border: 1px solid var(--garis); padding: 14px 18px; margin-bottom: 10px;
          break-inside: avoid; }
.temuan .kepala { display: flex; align-items: center; gap: 10px; }
.temuan h3 { font-size: 14px; font-weight: 600; }
.temuan p { margin-top: 8px; }
.saran { display: grid; grid-template-columns: 56px 1fr; gap: 10px; margin-top: 10px;
         padding-top: 10px; border-top: 1px solid var(--garis); }
.saran span { color: var(--aksen); font-size: 11px; font-weight: 600; letter-spacing: .08em;
              text-transform: uppercase; padding-top: 2px; }
.saran p { margin: 0; color: var(--redup); }
dl > div { display: grid; grid-template-columns: 150px 1fr; gap: 14px; padding: 8px 0;
           border-bottom: 1px solid var(--garis); break-inside: avoid; }
dl > div:last-child { border-bottom: none; }
dt { font-weight: 600; }
dd { color: var(--redup); font-size: 13px; }
footer { display: flex; justify-content: space-between; gap: 16px; border-top: 1px solid var(--garis);
         color: var(--redup); font-size: 12px; padding: 12px 32px; }
@media (max-width: 640px) {
  body { padding: 0; }
  .lembar { border: none; border-radius: 0; }
  header, main, footer { padding-left: 16px; padding-right: 16px; }
  .angka { grid-template-columns: repeat(2, 1fr); }
  .kartu:nth-child(3) { border-left: none; }
  .kartu:nth-child(n+3) { border-top: 1px solid var(--garis); }
  .baris { grid-template-columns: 1fr; gap: 4px; }
  dl > div { grid-template-columns: 1fr; gap: 2px; }
  td.skala-sel { display: none; }
}
@page { size: A4; margin: 12mm; }
@media print {
  body { background: var(--kertas); padding: 0; font-size: 12px; }
  .lembar { max-width: none; border: none; border-radius: 0; }
  header, main, footer { padding-left: 16px; padding-right: 16px; }
  .kartu b { font-size: 17px; }
}
"""


# `_warna_di_palet(rgb, pal)`: warna kartu dihitung memakai tema aktif; fungsi ini mencari
# padanannya di palet laporan. Bila `rgb` kosong dipakai warna teks. Lalu untuk tiap palet sumber
# (`P` aktif, `NEON`, `TERANG`) dan tiap nama warna status (hijau, oranye, merah, abu), jika
# nilainya sama dengan `rgb`, dikembalikan warna sama dari palet laporan. Jika tidak ada yang cocok,
# `rgb` dipakai apa adanya.
def _warna_di_palet(rgb, pal):
    """Warna kartu dihitung dengan tema yang aktif; ubah ke padanannya di palet laporan."""
    if rgb is None:
        return pal["teks"]
    for sumber in (tema.P, tema.NEON, tema.TERANG):
        for kunci in ("hijau", "oranye", "merah", "abu"):
            if sumber[kunci] == rgb:
                return pal[kunci]
    return rgb


# `_LOGO_SVG` adalah logo SVG (gambar vektor dalam teks): kotak bersudut membulat berwarna aksen
# dengan ikon petir putih. Potongan string berurutan digabung otomatis oleh Python. `_TAG_LEVEL`
# memetakan level ke label tag (Aman, Info, Peringatan, Bahaya).
_LOGO_SVG = (
    "<svg class='logo' viewBox='0 0 34 34' width='34' height='34' aria-hidden='true'>"
    "<rect x='1' y='1' width='32' height='32' rx='3' style='fill:var(--aksen)'/>"
    "<g transform='translate(8 8) scale(.75)'><polygon style='fill:var(--tombol)' "
    "points='13.5,2.5 5.5,13.2 11,13.2 10,21.5 18.5,10.3 13,10.3'/></g></svg>")

_TAG_LEVEL = {"ok": "Aman", "info": "Info", "peringatan": "Peringatan", "bahaya": "Bahaya"}


# `_sumbu(tanda)` membuat sumbu angka di kepala tabel: tiap `(posisi %, teks)` menjadi `<span>` yang
# diposisikan absolut dengan `left:posisi%`. Format `{p:.1f}` membulatkan satu desimal.
def _sumbu(tanda):
    """Angka skala di kepala tabel: [(posisi %, teks)]."""
    return "<div class='sumbu'>" + "".join(
        f"<span style='left:{p:.1f}%'>{escape(t)}</span>" for p, t in tanda) + "</div>"


# `_chip(teks, rgb)` membuat label status kecil. Warnanya diteruskan sebagai variabel CSS `--warna`
# (hex) dan `--tipis` (versi transparan 12 % lewat `tema.rgba`).
def _chip(teks, rgb):
    hx = tema.hex_warna
    return (f"<span class='chip' style='--warna:{hx(rgb)};--tipis:{tema.rgba(rgb, 0.12)}'>"
            f"{escape(teks)}</span>")


# `_html_neraca(v, pal)` membuat dua batang neraca daya dengan skala sama. Mengambil grid, PV,
# beban, dan rugi (rugi kW dibagi 1000 menjadi MW; `or 0.0` mengganti `None`). `sumber` = daftar
# (nama, nilai, warna) untuk pembangkitan (grid hanya bila positif, `max(..., 0)`), `pakai` =
# pemakaian (beban, rugi, dan daya yang dikirim balik ke grid bila grid negatif). `total` = nilai
# terbesar dari dua sisi sebagai skala; jika hampir nol, tidak ada yang digambar.
def _html_neraca(v, pal):
    """Dua batang: dari mana daya datang dan ke mana perginya (skala sama)."""
    hx = tema.hex_warna
    grid, gen = v.get("grid_mw") or 0.0, v.get("gen_mw") or 0.0
    beban, rugi = v.get("beban_mw") or 0.0, (v.get("rugi_kw") or 0.0) / 1000
    sumber = [("Grid", max(grid, 0.0), pal["aksen"]),
              ("PV / generator", max(gen, 0.0), pal["hijau"])]
    pakai = [("Beban", max(beban, 0.0), pal["kabel"]),
             ("Rugi saluran dan trafo", max(rugi, 0.0), pal["oranye"]),
             ("Dikirim balik ke grid", max(-grid, 0.0), pal["abu"])]
    total = max(sum(x[1] for x in sumber), sum(x[1] for x in pakai))
    if total <= 1e-9:
        return ""

    # Fungsi dalam `batang(judul, item)` membuat satu baris batang. Tiap segmen yang nilainya
    # bermakna dihitung persen terhadap jumlah barisnya, lalu dibuat elemen `<i>` dengan lebar
    # proporsional terhadap `total` (agar kedua batang sama skala). Persen ditulis di dalam segmen
    # hanya bila segmen cukup lebar (≥ 9 %). Atribut `title` memberi tooltip. Hasilnya satu baris:
    # judul, batang, dan jumlah MW.
    def batang(judul, item):
        jumlah = sum(x[1] for x in item)
        potong = ""
        for nama, n, w in item:
            if n <= 1e-9:
                continue
            persen = n / jumlah * 100
            isi = f"<em>{angka(persen, 0)}%</em>" if persen >= 9 else ""
            potong += (f"<i style='width:{n / total * 100:.2f}%;background:{hx(w)}' "
                       f"title='{escape(nama)}: {angka(n, 2)} MW'>{isi}</i>")
        return (f"<div class='baris'><span class='tajuk'>{judul}</span>"
                f"<div class='batang'>{potong}</div>"
                f"<span class='jumlah'>{angka(jumlah, 2)} MW</span></div>")

    # Legenda `kunci`: daftar item berwarna beserta nilai MW untuk semua segmen bermakna. Fungsi
    # mengembalikan batang Pembangkitan, batang Pemakaian, lalu legenda.
    kunci = "".join(
        f"<li><i style='background:{hx(w)}'></i>{escape(nama)} <b>{angka(n, 2)} MW</b></li>"
        for nama, n, w in sumber + pakai if n > 1e-9)
    return batang("Pembangkitan", sumber) + batang("Pemakaian", pakai) + f"<ul class='kunci'>{kunci}</ul>"


# `_html_tegangan(bus, pal)` membuat tabel tegangan dengan skala. `lo`/`hi` = batas kritis bawah dan
# atas sebagai ujung skala. `pos(x)` mengubah tegangan menjadi posisi persen pada skala (dijepit 0
# sampai 1 dengan `min(max())`). `p1`, `p2` = posisi batas aman. Tiga zona: merah (di bawah aman),
# hijau (aman), merah (di atas aman). Sumbu angka diberi label pada lima titik (`lo`, V_MIN, 1,0,
# V_MAKS, `hi`).
def _html_tegangan(bus, pal):
    hx = tema.hex_warna
    lo, hi = tema.V_KRITIS_MIN, tema.V_KRITIS_MAKS

    def pos(x):
        return min(max((x - lo) / (hi - lo), 0.0), 1.0) * 100

    p1, p2 = pos(tema.V_MIN), pos(tema.V_MAKS)
    merah, hijau = tema.rgba(pal["merah"], 0.17), tema.rgba(pal["hijau"], 0.22)
    zona = (f"<i class='z' style='left:0;width:{p1:.1f}%;background:{merah}'></i>"
            f"<i class='z' style='left:{p1:.1f}%;width:{p2 - p1:.1f}%;background:{hijau}'></i>"
            f"<i class='z' style='left:{p2:.1f}%;right:0;background:{merah}'></i>")
    sumbu = _sumbu([(pos(x), angka(x, 2)) for x in (lo, tema.V_MIN, 1.0, tema.V_MAKS, hi)])
    # Untuk tiap bus: `tema.status_tegangan(vm)` mengembalikan teks status dan kunci warna. Bila
    # tidak aman, angkanya diberi warna status. Baris tabel berisi nama, angka tegangan, skala
    # dengan penanda posisi (`.tanda`), dan chip status. Baris 961-963 menyusun tabel lengkap dengan
    # kepala dan isi.
    baris = []
    for nama, vm in bus:
        status, kunci = tema.status_tegangan(vm)
        aman = kunci == "hijau"
        w = hx(pal[kunci])
        baris.append(
            f"<tr><td class='nama'>{escape(nama)}</td>"
            f"<td class='num'" + ("" if aman else f" style='color:{w}'") + f">{angka(vm, 3)}</td>"
            f"<td class='skala-sel'><div class='skala'>{zona}"
            f"<b class='tanda' style='left:{pos(vm):.1f}%;background:{w}'></b></div></td>"
            f"<td>{_chip(status, pal[kunci])}</td></tr>")
    return ("<table><thead><tr><th>Bus</th><th class='num'>Tegangan (pu)</th>"
            f"<th class='skala-sel'>{sumbu}</th><th>Status</th></tr></thead>"
            f"<tbody>{''.join(baris)}</tbody></table>")


# `_html_loading(elemen, pal)` membuat tabel loading dengan pola mirip. Zona hijau sampai batas
# waspada, oranye sesudahnya. Status ditentukan dari loading: di atas kritis "Kelebihan beban"
# (merah), di atas waspada "Hampir penuh" (oranye), selain itu "Aman" (hijau). Isi batang dijepit 0
# sampai 100 % agar tidak keluar skala.
def _html_loading(elemen, pal):
    hx = tema.hex_warna
    waspada, kritis = tema.LOADING_WASPADA, tema.LOADING_KRITIS
    hijau, oranye = tema.rgba(pal["hijau"], 0.22), tema.rgba(pal["oranye"], 0.25)
    zona = (f"<i class='z' style='left:0;width:{waspada:.1f}%;background:{hijau}'></i>"
            f"<i class='z' style='left:{waspada:.1f}%;right:0;background:{oranye}'></i>")
    sumbu = _sumbu([(0, "0"), (50, "50"), (waspada, f"{angka(waspada, 0)}"), (100, "100 %")])
    baris = []
    for nama, ld in elemen:
        if ld > kritis:
            status, kunci = "Kelebihan beban", "merah"
        elif ld > waspada:
            status, kunci = "Hampir penuh", "oranye"
        else:
            status, kunci = "Aman", "hijau"
        aman = kunci == "hijau"
        w = hx(pal[kunci])
        isi = min(max(ld, 0.0), 100.0)
        baris.append(
            f"<tr><td class='nama'>{escape(nama)}</td>"
            f"<td class='num'" + ("" if aman else f" style='color:{w}'") + f">{angka(ld, 1)} %</td>"
            f"<td class='skala-sel'><div class='skala'>{zona}"
            f"<i class='isi' style='width:{isi:.1f}%;background:{w}'></i></div></td>"
            f"<td>{_chip(status, pal[kunci])}</td></tr>")
    return ("<table><thead><tr><th>Elemen</th><th class='num'>Loading</th>"
            f"<th class='skala-sel'>{sumbu}</th><th>Status</th></tr></thead>"
            f"<tbody>{''.join(baris)}</tbody></table>")


# `ke_html(...)` merakit laporan HTML lengkap. Parameter: `terang` untuk palet cetak, `waktu` teks
# tanggal, `gambar_png` diagram dalam base64. `pal` = palet; `huruf` = daftar font antarmuka dari
# tema dirangkai jadi nilai CSS `font-family` (dengan cadangan `sans-serif`); `huruf_angka` = font
# mono (`[:-1]` membuang elemen terakhir daftar, cadangan generik).
def ke_html(laporan, judul_dokumen="", terang=False, waktu="", gambar_png=""):
    """HTML laporan. terang=True untuk berkas ekspor/cetak, False mengikuti tema aktif.

    `waktu` (opsional) adalah teks tanggal pembuatan yang ditampilkan di kepala laporan.
    `gambar_png` (opsional) adalah diagram jaringan sebagai PNG berkode base64.
    Judul berbentuk "Jenis: nama proyek" dipecah jadi judul dan baris Proyek di kepala.
    """
    pal = _palet(terang)
    hx = tema.hex_warna
    huruf = ", ".join(f"'{f}'" for f in tema.FONT_UI) + ", sans-serif"
    huruf_angka = ", ".join(f"'{f}'" for f in tema.FONT_MONO[:-1]) + ", monospace"
    # `variabel` memetakan nama variabel CSS ke warna palet dalam hex. `akar` merangkainya menjadi
    # blok `:root{--halaman:...;}` yang dibaca oleh CSS. `judul` dipakai bila ada, jika tidak
    # "Laporan analisis jaringan". Judul berbentuk "Jenis: nama proyek" dipecah dengan `split(": ",
    # 1)` menjadi judul tampil dan nama proyek.
    variabel = {
        "halaman": hx(pal["latar"]), "kertas": hx(pal["kanvas"]), "kartu": hx(pal["kartu"]),
        "garis": hx(pal["garis"]), "teks": hx(pal["teks"]), "redup": hx(pal["redup"]),
        "aksen": hx(pal["aksen"]), "tombol": hx(pal["tombol_teks"]),
        "huruf": huruf, "huruf-angka": huruf_angka,
    }
    akar = ":root{" + "".join(f"--{k}:{v};" for k, v in variabel.items()) + "}"
    judul = judul_dokumen or "Laporan analisis jaringan"
    proyek = ""
    judul_tampil = judul
    if ": " in judul:
        judul_tampil, proyek = judul.split(": ", 1)

    # Dua fungsi pembantu. `warna_level(level)` mengubah level menjadi warna hex. `status_rgb`
    # memetakan warna status palet ke namanya; `penanda(rgb)` menghasilkan kotak kecil berwarna
    # `<i>` hanya bila warna kartu merupakan warna status (hijau/oranye/merah), bukan abu atau teks.
    def warna_level(level):
        return hx(tema.warna_level(level, pal))

    status_rgb = {tuple(pal[k]): k for k in ("hijau", "oranye", "merah")}

    def penanda(rgb):
        c = tuple(_warna_di_palet(rgb, pal))
        return f"<i style='background:{hx(c)}'></i>" if c in status_rgb else ""

    # Menyusun empat kartu angka: tiap kartu berisi penanda warna, judul (dari `JUDUL_KARTU`) dan
    # nilai. `v` = data visual laporan (atau kamus kosong).
    kartu = "".join(
        f"<div class='kartu'><small>{penanda(rgb)}{escape(JUDUL_KARTU.get(nama, nama))}</small>"
        f"<b>{escape(nilai)}</b></div>"
        for nama, nilai, rgb in laporan.kartu)
    v = laporan.visual or {}

    # Daftar `bagian` (potongan HTML tiap bab). Jika ada `gambar_png`, bab "Diagram jaringan" berisi
    # gambar yang disematkan sebagai data URI. Jika ada data visual: bab "Neraca daya" (batang plus
    # catatan aliran inti), "Tegangan tiap bus" dan "Loading saluran dan trafo" (jika datanya ada).
    # Jika tidak ada data visual, dipakai bab "Ke mana daya mengalir" berisi kalimat aliran.
    bagian = []
    if gambar_png:
        bagian.append(
            "<h2>Diagram jaringan</h2><figure>"
            f"<img alt='Diagram jaringan dengan hasil power flow' src='data:image/png;base64,{gambar_png}'>"
            "<figcaption>Diagram satu garis dengan hasil perhitungan pada tiap komponen."
            "</figcaption></figure>")
    if v:
        neraca = _html_neraca(v, pal)
        catatan = "".join(f"<li>{escape(b)}</li>" for b in v.get("aliran_inti", []))
        bagian.append("<h2>Neraca daya</h2>" + neraca
                      + (f"<ul class='catatan'>{catatan}</ul>" if catatan else ""))
        if v.get("bus"):
            bagian.append("<h2>Tegangan tiap bus</h2>" + _html_tegangan(v["bus"], pal))
        if v.get("elemen"):
            bagian.append("<h2>Loading saluran dan trafo</h2>" + _html_loading(v["elemen"], pal))
    else:
        aliran = "".join(f"<li>{escape(b)}</li>" for b in laporan.aliran)
        bagian.append(f"<h2>Ke mana daya mengalir</h2><ul class='catatan'>{aliran}</ul>")

    # Bab Temuan dan saran: tiap temuan menjadi `<article>` dengan tag level, judul, penjelasan, dan
    # kotak saran bila ada (warna lewat variabel `--warna`). Lalu bab "Istilah singkat" dari
    # `GLOSARIUM` sebagai daftar definisi.
    temuan = "".join(
        f"<article class='temuan' style='--warna:{warna_level(t.level)};"
        f"--tipis:{tema.rgba(tema.warna_level(t.level, pal), 0.12)}'>"
        f"<div class='kepala'><span class='tag'>{_TAG_LEVEL.get(t.level, t.level)}</span>"
        f"<h3>{escape(t.judul)}</h3></div><p>{escape(t.penjelasan)}</p>"
        + (f"<div class='saran'><span>Saran</span><p>{escape(t.saran)}</p></div>" if t.saran else "")
        + "</article>"
        for t in laporan.temuan)
    bagian.append(f"<h2>Temuan dan saran</h2>{temuan}")
    istilah = "".join(f"<div><dt>{escape(k)}</dt><dd>{escape(v_)}</dd></div>"
                      for k, v_ in GLOSARIUM)
    bagian.append(f"<h2>Istilah singkat</h2><dl>{istilah}</dl>")

    # Baris `meta` di kepala: nama proyek (bila ada), waktu pembuatan (bila ada), dan batas tegangan
    # yang dipakai (`–` memisahkan nilai bawah dan atas).
    meta = ""
    if proyek:
        meta += f"<span>Proyek <b>{escape(proyek)}</b></span>"
    if waktu:
        meta += f"<span>Dibuat <b>{escape(waktu)}</b></span>"
    meta += f"<span>Batas tegangan <b>{angka(tema.V_MIN, 2)}–{angka(tema.V_MAKS, 2)} pu</b></span>"

    # Mengembalikan dokumen HTML utuh: doctype, kepala dokumen (judul, `<style>` berisi `akar` dan
    # CSS), lalu kepala laporan (logo, merek, judul, meta), pita status berwarna, ringkasan, empat
    # kartu, semua bab (`"".join(bagian)`), dan kaki laporan yang menyebut batas yang dipakai.
    return (
        "<!DOCTYPE html>\n<html lang='id'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{escape(judul)}</title><style>{akar}{_CSS_LAPORAN}</style></head><body>"
        f"<div class='lembar'><header><div class='atas'>{_LOGO_SVG}"
        "<span class='merek'>Pandapower Viz</span><span class='jenis'>Power flow</span></div>"
        f"<h1>{escape(judul_tampil)}</h1><div class='meta'>{meta}</div></header><main>"
        f"<div class='status' style='--warna:{warna_level(laporan.level)};"
        f"--tipis:{tema.rgba(tema.warna_level(laporan.level, pal), 0.08)}'>"
        f"<span class='tag'>{escape(laporan.status)}</span>"
        f"<span class='isi'>{escape(laporan.judul)}</span></div>"
        f"<p class='ringkasan'>{escape(laporan.ringkasan)}</p>"
        f"<div class='angka'>{kartu}</div>"
        + "".join(bagian)
        + "</main><footer><span>Batas yang dipakai: tegangan "
        f"{angka(tema.V_MIN, 2)}–{angka(tema.V_MAKS, 2)} pu, waspada loading di atas "
        f"{angka(tema.LOADING_WASPADA, 0)}%.</span><span>Dibuat dengan Pandapower Viz</span>"
        "</footer></div></body></html>")


# `ke_teks(laporan, judul_dokumen)` menghasilkan versi teks biasa. Jika ada judul, ditulis dengan
# garis `=` sepanjang judul. Lalu baris status, ringkasan, daftar kalimat aliran (`  - ...`), dan
# tiap temuan: `[LEVEL] judul`, penjelasan, serta saran bila ada. Digabung dengan baris baru dan
# diakhiri satu baris kosong.
def ke_teks(laporan, judul_dokumen=""):
    """Versi teks biasa, untuk ditempel ke laporan."""
    baris = []
    if judul_dokumen:
        baris += [judul_dokumen, "=" * len(judul_dokumen), ""]
    baris += [f"STATUS: {laporan.status} - {laporan.judul}", "", laporan.ringkasan, "",
              "Ke mana daya mengalir:"]
    baris += [f"  - {b}" for b in laporan.aliran]
    baris += ["", "Temuan dan saran:"]
    for t in laporan.temuan:
        baris.append(f"  [{t.level.upper()}] {t.judul}")
        baris.append(f"      {t.penjelasan}")
        if t.saran:
            baris.append(f"      Saran: {t.saran}")
    return "\n".join(baris) + "\n"
