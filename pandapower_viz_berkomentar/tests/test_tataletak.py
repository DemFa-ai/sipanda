"""Tes penataan label (tanpa GUI).  Jalankan: python -m tests.test_tataletak"""
# Docstring dan impor modul `tataletak` dengan alias `tl`.
from app.inti import tataletak as tl


# `_jaringan_3bus(dengan_hasil)`: data masukan `tata_diagram` yang meniru contoh 3-bus lengkap
# dengan perkiraan ukuran teks. `bus`: tiga bus (titik tengah, lebar, ukuran nama 30×16 dan info
# 100×16); `badge` (118×20) hanya ada pada bus3 bila `dengan_hasil` (keterangan "Tegangan rendah").
# `simpul`: grid, dua beban, satu PV beserta ukuran teks dan jarak `teks_x`. `saluran`: daftar jalur
# titik; saluran beralabel hanya line1 dan line2, sambungan (conn) tanpa label.
def _jaringan_3bus(dengan_hasil=True):
    """Meniru contoh.isi_3bus lengkap dengan hasil power flow (ukuran teks perkiraan)."""
    bus = [
        {"id": "bus1", "cx": 440, "cy": 200, "lebar": 360, "nama": (30, 16),
         "info": (100, 16), "badge": None},
        {"id": "bus2", "cx": 360, "cy": 360, "lebar": 220, "nama": (30, 16),
         "info": (100, 16), "badge": None},
        {"id": "bus3", "cx": 620, "cy": 360, "lebar": 220, "nama": (30, 16),
         "info": (100, 16), "badge": (118, 20) if dengan_hasil else None},
    ]
    simpul = [
        {"id": "grid1", "cx": 440, "cy": 80, "jenis": "grid", "teks": (96, 45), "teks_x": 32},
        {"id": "load1", "cx": 360, "cy": 480, "jenis": "load", "teks": (60, 45), "teks_x": 22},
        {"id": "gen1", "cx": 560, "cy": 480, "jenis": "gen", "teks": (96, 45), "teks_x": 32},
        {"id": "load2", "cx": 700, "cy": 480, "jenis": "load", "teks": (60, 45), "teks_x": 22},
    ]
    saluran = [
        {"id": "conn1", "titik": [(440, 103), (440, 200)], "label": None},
        {"id": "line1", "titik": [(367, 200), (367, 360)], "label": (80, 22)},
        {"id": "line2", "titik": [(470, 360), (510, 360)], "label": (80, 22)},
        {"id": "conn2", "titik": [(360, 360), (360, 464)], "label": None},
        {"id": "conn3", "titik": [(560, 360), (560, 457)], "label": None},
        {"id": "conn4", "titik": [(700, 360), (700, 464)], "label": None},
    ]
    return bus, simpul, saluran


# `_semua_persegi(...)`: mengumpulkan persegi semua label hasil penataan dalam kamus `{nama:
# persegi}`. Untuk bus: nama, info, badge (bila ada); simpul: teks; saluran: label bila ada.
# `*s["teks"]` membuka tuple (lebar, tinggi) menjadi dua argumen.
def _semua_persegi(bus, simpul, saluran, hasil):
    """Persegi semua label hasil penataan: {nama: rect}."""
    r = {}
    for b in bus:
        h = hasil["bus"][b["id"]]
        for k in ("nama", "info", "badge"):
            if h[k] is not None:
                w, t = b[k]
                r[f"{b['id']}.{k}"] = tl.persegi(h[k][0], h[k][1], w, t)
    for s in simpul:
        x, y = hasil["simpul"][s["id"]]
        r[s["id"]] = tl.persegi(x, y, *s["teks"])
    for l in saluran:
        if l["label"]:
            x, y = hasil["saluran"][l["id"]]
            r[l["id"]] = tl.persegi(x, y, *l["label"])
    return r


# `_rintangan(...)`: membuat rintangan dengan cara yang sama seperti kode asli: batang bus (±3 px),
# simbol komponen sesuai `UKURAN_SIMBOL`, dan tiap segmen saluran (±1 px). Dihitung sendiri agar tes
# memeriksa hasil tanpa mengandalkan modul yang diuji.
def _rintangan(bus, simpul, saluran):
    out = []
    for b in bus:
        out.append((b["cx"] - b["lebar"] / 2, b["cy"] - 3, b["cx"] + b["lebar"] / 2, b["cy"] + 3))
    for s in simpul:
        sx, sy = tl.UKURAN_SIMBOL[s["jenis"]]
        out.append((s["cx"] - sx, s["cy"] - sy, s["cx"] + sx, s["cy"] + sy))
    for l in saluran:
        for p, q in zip(l["titik"], l["titik"][1:]):
            out.append((min(p[0], q[0]) - 1, min(p[1], q[1]) - 1,
                        max(p[0], q[0]) + 1, max(p[1], q[1]) + 1))
    return out


# `_tidak_ada_tabrakan(...)`: mengembalikan daftar masalah berupa pasangan yang tumpang tindih: tiap
# label dibandingkan dengan label sesudahnya dan dengan tiap rintangan. Daftar kosong berarti
# diagram bersih.
def _tidak_ada_tabrakan(bus, simpul, saluran, hasil):
    label = _semua_persegi(bus, simpul, saluran, hasil)
    rint = _rintangan(bus, simpul, saluran)
    nama = list(label)
    masalah = []
    for i, a in enumerate(nama):
        for b in nama[i + 1:]:
            if tl.ada_tindih(label[a], label[b]):
                masalah.append((a, b))
        for r in rint:
            if tl.ada_tindih(label[a], r):
                masalah.append((a, r))
    return masalah


# `test_tata_default_memang_bertabrakan`: membuktikan bahwa posisi bawaan lama memang bertabrakan
# (nama Bus 3 menimpa label Line 2, dan tegangan Bus 3 dilintasi garis PV). Ini menjustifikasi
# adanya algoritma penataan.
def test_tata_default_memang_bertabrakan():
    """Posisi bawaan lama (nama di kiri atas, label saluran di tengah) menimpa Bus 3."""
    bus, simpul, saluran = _jaringan_3bus()
    nama_bus3 = tl.persegi(510, 360 - 30, 30, 16)               # nama bus 3 bawaan
    label_line2 = tl.persegi(490 - 40, 360 - 30, 80, 22)        # label Line 2 di atas garis
    assert tl.ada_tindih(nama_bus3, label_line2)
    info_bus3 = tl.persegi(510, 360 + 12, 100, 16)              # tegangan bus 3 bawaan
    assert tl.ada_tindih(info_bus3, (558, 363, 562, 457))        # dilintasi garis PV


# `test_contoh_3bus_tanpa_tabrakan`: dengan dan tanpa hasil power flow, hasil `tata_diagram` tidak
# boleh punya tabrakan sama sekali. Argumen kedua `assert` menunjukkan kasus mana yang gagal.
def test_contoh_3bus_tanpa_tabrakan():
    for dengan_hasil in (True, False):
        bus, simpul, saluran = _jaringan_3bus(dengan_hasil)
        hasil = tl.tata_diagram(bus, simpul, saluran)
        assert _tidak_ada_tabrakan(bus, simpul, saluran, hasil) == [], dengan_hasil


# `test_label_tetap_dekat_komponennya`: penataan tidak boleh melempar label terlalu jauh. Nama tiap
# bus harus berada dalam 60 px vertikal dari batang dan dalam rentang horizontal batang; label Line
# 2 harus dekat saluran pendeknya (selisih kurang dari 90 px horizontal dan 60 px vertikal).
def test_label_tetap_dekat_komponennya():
    bus, simpul, saluran = _jaringan_3bus()
    hasil = tl.tata_diagram(bus, simpul, saluran)
    # nama bus tetap di dekat batangnya (maksimal dua baris di atas atau bawah)
    for b in bus:
        x, y = hasil["bus"][b["id"]]["nama"]
        assert abs((y + 8) - b["cy"]) < 60
        assert b["cx"] - b["lebar"] / 2 - 1 <= x <= b["cx"] + b["lebar"] / 2
    # label Line 2 tidak jauh dari saluran pendeknya
    x, y = hasil["saluran"]["line2"]
    assert abs(x + 40 - 490) < 90 and abs(y + 11 - 360) < 60


# `test_tanpa_tabrakan_cukup_pakai_posisi_bawaan`: pada jaringan longgar (satu bus), label harus
# memakai kandidat pertama yang paling disukai: nama di sisi atas kiri batang dan info di sisi bawah
# kiri (nilai y tepat sesuai rumus `calon_sepanjang_bar`).
def test_tanpa_tabrakan_cukup_pakai_posisi_bawaan():
    """Jaringan longgar: tiap label tetap di posisi yang paling disukai (kandidat pertama)."""
    bus = [{"id": "b", "cx": 300, "cy": 200, "lebar": 200, "nama": (30, 16),
            "info": (80, 16), "badge": None}]
    hasil = tl.tata_diagram(bus, [], [])
    assert hasil["bus"]["b"]["nama"] == (200, 200 - 14 - 16)
    assert hasil["bus"]["b"]["info"] == (200, 200 + 12)


# `test_nama_bus_menghindari_garis_yang_naik`: ada garis vertikal tepat di ujung kiri bus; nama bus
# harus bergeser sehingga tidak berpotongan dengan garis itu.
def test_nama_bus_menghindari_garis_yang_naik():
    """Garis ke atas tepat di ujung kiri bus: nama bergeser, tidak dilintasi garis."""
    bus = [{"id": "b", "cx": 300, "cy": 200, "lebar": 200, "nama": (30, 16),
            "info": (80, 16), "badge": None}]
    saluran = [{"id": "l", "titik": [(210, 100), (210, 200)], "label": None}]
    hasil = tl.tata_diagram(bus, [], saluran)
    x, y = hasil["bus"]["b"]["nama"]
    assert not tl.ada_tindih(tl.persegi(x, y, 30, 16), (208.5, 100, 211.5, 200))


# `test_bus_padat_tetap_tanpa_tabrakan`: dua bus berdampingan, rapat, dengan banyak saluran turun
# dan satu saluran penghubung berlabel; hasilnya tetap harus tanpa tabrakan (uji beban algoritma).
def test_bus_padat_tetap_tanpa_tabrakan():
    """Dua bus berdampingan dan rapat dengan banyak saluran turun."""
    bus = [
        {"id": "a", "cx": 200, "cy": 200, "lebar": 200, "nama": (30, 16), "info": (100, 16),
         "badge": (110, 20)},
        {"id": "b", "cx": 420, "cy": 200, "lebar": 200, "nama": (30, 16), "info": (100, 16),
         "badge": None},
    ]
    saluran = [
        {"id": "ab", "titik": [(300, 200), (320, 200)], "label": (80, 22)},
        {"id": "d1", "titik": [(130, 200), (130, 300)], "label": None},
        {"id": "d2", "titik": [(220, 200), (220, 300)], "label": None},
        {"id": "d3", "titik": [(380, 200), (380, 300)], "label": None},
        {"id": "d4", "titik": [(470, 200), (470, 300)], "label": None},
    ]
    hasil = tl.tata_diagram(bus, [], saluran)
    assert _tidak_ada_tabrakan(bus, [], saluran, hasil) == []


# `test_hasil_deterministik`: memanggil `tata_diagram` dua kali dengan masukan sama harus memberi
# hasil identik (tata letak tidak boleh acak atau melompat-lompat).
def test_hasil_deterministik():
    bus, simpul, saluran = _jaringan_3bus()
    assert tl.tata_diagram(bus, simpul, saluran) == tl.tata_diagram(bus, simpul, saluran)


# `test_kecepatan_jaringan_besar`: 40 bus (8 kolom × 5 baris) dengan badge tiap bus kelima dan
# saluran berlabel; waktu penataan (diukur dengan `time.time()`) harus kurang dari 2 detik karena
# fungsi ini dipanggil tiap kali komponen digeser.
def test_kecepatan_jaringan_besar():
    """40 bus dengan label lengkap harus selesai cepat (dipanggil saat menggeser komponen)."""
    import time
    bus, saluran = [], []
    for i in range(40):
        cx, cy = 200 + (i % 8) * 260, 200 + (i // 8) * 160
        bus.append({"id": f"b{i}", "cx": cx, "cy": cy, "lebar": 200, "nama": (30, 16),
                    "info": (100, 16), "badge": (110, 20) if i % 5 == 0 else None})
        if i % 8:
            saluran.append({"id": f"l{i}", "titik": [(cx - 160, cy), (cx - 100, cy)],
                            "label": (80, 22)})
    t0 = time.time()
    tl.tata_diagram(bus, [], saluran)
    assert time.time() - t0 < 2.0


# Blok eksekusi langsung.
if __name__ == "__main__":
    for nama, fungsi in list(globals().items()):
        if nama.startswith("test_"):
            fungsi()
            print("lulus:", nama)
