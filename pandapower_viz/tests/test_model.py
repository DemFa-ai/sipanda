"""Tes model data (tanpa GUI, tanpa pandapower).

Jalankan dari folder utama proyek:  python -m tests.test_model   atau   pytest
"""
# Docstring: tes model data, tanpa GUI dan tanpa pandapower; dijalankan lewat `python -m
# tests.test_model` atau `pytest`. Mengimpor `os`, `tempfile` (folder sementara), modul `contoh`,
# serta `VERSI` dan `Proyek`.
import os
import tempfile

from app.inti import contoh
from app.inti.model import VERSI, Proyek


# `test_aturan_sambungan`: membuat dua bus, satu beban, satu PV, lalu satu sambungan sah
# (bus1-beban). Loop mencoba empat sambungan yang seharusnya ditolak: bus ke dirinya sendiri, beban
# ke PV (tanpa bus), bus2 ke beban yang sudah punya batas 1 sambungan, dan bus1-beban lagi
# (duplikat). Jika `tambah_link` melempar `ValueError` tes lanjut (`continue`); jika tidak, `raise
# AssertionError` menandai tes gagal.
def test_aturan_sambungan():
    p = Proyek()
    b1 = p.tambah_node("bus", 0, 0)
    b2 = p.tambah_node("bus", 200, 0)
    beban = p.tambah_node("load", 0, 200)
    gen = p.tambah_node("gen", 200, 200)
    p.tambah_link(b1, beban)
    for dari, ke in [(b1, b1), (beban, gen), (b2, beban), (b1, beban)]:
        try:
            p.tambah_link(dari, ke)
        except ValueError:
            continue
        raise AssertionError(f"Sambungan {dari}-{ke} seharusnya ditolak")


# `test_grid_hanya_satu_sambungan`: grid disambung ke bus1, lalu mencoba menyambung ke bus2. Harus
# `ValueError` (batas grid = 1). Jika error muncul tes `return` (lulus), jika tidak
# `AssertionError`.
def test_grid_hanya_satu_sambungan():
    p = Proyek()
    b1 = p.tambah_node("bus", 0, 0)
    b2 = p.tambah_node("bus", 200, 0)
    g = p.tambah_node("grid", 0, -100)
    p.tambah_link(g, b1)
    try:
        p.tambah_link(g, b2)
    except ValueError:
        return
    raise AssertionError("Grid seharusnya hanya boleh tersambung ke satu bus")


# `test_ringkas_teks`: proyek kosong menghasilkan teks kosong; setelah `isi_3bus`, ringkasan harus
# tepat "3 bus, 2 line, 2 beban, 1 PV, 1 grid" dan jumlah line 2. Kata `assert` memeriksa kondisi.
def test_ringkas_teks():
    p = Proyek()
    assert p.ringkas_teks() == ""
    contoh.isi_3bus(p)
    assert p.ringkas_teks() == "3 bus, 2 line, 2 beban, 1 PV, 1 grid"
    assert p.jumlah()["line"] == 2


# `test_komponen_di_bus`: pada contoh 3 bus, beban di `bus3` hanya "Load 2", PV di `bus3` hanya "PV
# 1", dan `bus1` tidak punya beban (daftar kosong).
def test_komponen_di_bus():
    p = Proyek()
    contoh.isi_3bus(p)
    assert [n["label"] for n in p.komponen_di_bus("bus3", "load")] == ["Load 2"]
    assert [n["label"] for n in p.komponen_di_bus("bus3", "gen")] == ["PV 1"]
    assert p.komponen_di_bus("bus1", "load") == []


# `test_simpan_buka`: menyimpan contoh radial ke berkas JSON di folder sementara
# (`TemporaryDirectory` terhapus otomatis), memuatnya ke proyek baru, dan memastikan `nodes` dan
# `links` sama persis. Lalu menambah bus baru: jumlah node bertambah satu, yakni penomoran lanjut
# tanpa bentrok.
def test_simpan_buka():
    p = Proyek()
    contoh.isi_radial(p)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "uji.json")
        p.simpan(path)
        q = Proyek()
        q.buka(path)
    assert q.nodes == p.nodes
    assert q.links == p.links
    q.tambah_node("bus", 0, 0)  # penomoran lanjut, tidak bentrok
    assert len(q.nodes) == len(p.nodes) + 1


# `test_migrasi_file_versi_1`: menyiapkan kamus data format lama (versi 1) secara manual: bus1
# bertanda `slack: True` dengan `vm_pu` 1,02, bus2, satu beban, satu saluran, satu sambungan, dan
# penghitung nomor.
def test_migrasi_file_versi_1():
    """File lama (slack = centang pada bus) menjadi bus + komponen Grid."""
    lama = {
        "versi": 1,
        "nodes": {
            "bus1": {"id": "bus1", "tipe": "bus", "label": "Bus 1", "x": 100.0, "y": 100.0,
                     "params": {"vn_kv": 20.0, "slack": True, "vm_pu": 1.02}},
            "bus2": {"id": "bus2", "tipe": "bus", "label": "Bus 2", "x": 400.0, "y": 100.0,
                     "params": {"vn_kv": 20.0, "slack": False, "vm_pu": 1.0}},
            "load1": {"id": "load1", "tipe": "load", "label": "Load 1", "x": 400.0,
                      "y": 300.0, "params": {"p_mw": 1.0, "q_mvar": 0.2}},
        },
        "links": {
            "line1": {"id": "line1", "tipe": "line", "label": "Line 1", "dari": "bus1",
                      "ke": "bus2", "params": {"length_km": 2.0, "r_ohm_per_km": 0.3,
                                               "x_ohm_per_km": 0.1, "c_nf_per_km": 10.0,
                                               "max_i_ka": 0.4}},
            "conn1": {"id": "conn1", "tipe": "sambung", "label": "", "dari": "bus2",
                      "ke": "load1", "params": {}},
        },
        "hitung": {"bus": 2, "load": 1, "line": 1, "conn": 1},
    }
    # Memuat data lama dengan `isi_dari`, lalu memeriksa hasil migrasi: tepat satu Grid terbentuk
    # dengan `vm_pu` 1,02, tersambung ke `bus1`, parameter `slack` sudah hilang dari bus, parameter
    # `lebar` terisi default positif, versi data kini sama dengan `VERSI`, node baru tidak bentrok
    # id, dan data asli tidak berubah (`slack` masih `True`).
    p = Proyek()
    p.isi_dari(lama)
    grids = [n for n in p.nodes.values() if n["tipe"] == "grid"]
    assert len(grids) == 1
    assert grids[0]["params"]["vm_pu"] == 1.02
    assert p.bus_terhubung(grids[0]["id"]) == ["bus1"]
    assert "slack" not in p.nodes["bus1"]["params"]
    assert p.nodes["bus1"]["params"]["lebar"] > 0
    assert p.to_dict()["versi"] == VERSI
    # penomoran lanjut tanpa bentrok id
    baru = p.tambah_node("grid", 0, 0)
    assert baru not in {g["id"] for g in grids}
    # data asli tidak berubah
    assert lama["nodes"]["bus1"]["params"]["slack"] is True


# `test_file_dari_versi_lebih_baru_ditolak`: data berversi `VERSI + 1` harus memicu `ValueError`.
def test_file_dari_versi_lebih_baru_ditolak():
    p = Proyek()
    try:
        p.isi_dari({"versi": VERSI + 1, "nodes": {}, "links": {}})
    except ValueError:
        return
    raise AssertionError("File versi lebih baru seharusnya ditolak")


# `test_port_sambung_opsional_dan_tersimpan`: link dengan `port_dari="kanan"` dan `port_ke="kiri"`
# menyimpan nilai itu di link (bukan di `params`); setelah `to_dict` lalu `isi_dari` ke proyek lain,
# port tetap ada. Link tanpa port tidak boleh menambahkan kunci `port_dari`/`port_ke`
# (kompatibilitas).
def test_port_sambung_opsional_dan_tersimpan():
    p = Proyek()
    b1 = p.tambah_node("bus", 0, 0)
    b2 = p.tambah_node("bus", 200, 0)
    lid = p.tambah_link(b1, b2, port_dari="kanan", port_ke="kiri")
    assert p.links[lid]["port_dari"] == "kanan"
    assert p.links[lid]["port_ke"] == "kiri"
    assert "port_dari" not in p.links[lid]["params"]

    # ikut tersimpan saat proyek dibuka kembali
    q = Proyek()
    q.isi_dari(p.to_dict())
    assert q.links[lid]["port_dari"] == "kanan"
    assert q.links[lid]["port_ke"] == "kiri"

    # link tanpa pilihan port tetap kompatibel dan tidak menambah kunci
    beban = p.tambah_node("load", 0, 100)
    l2 = p.tambah_link(b1, beban)
    assert "port_dari" not in p.links[l2]
    assert "port_ke" not in p.links[l2]


# `test_penomoran_memakai_nomor_kosong`: membuat tiga bus (`bus1..bus3`), menghapus bus2 lalu bus
# baru harus kembali bernama `bus2` dengan label "Bus 2"; menghapus `bus1` lalu bus baru menjadi
# `bus1`. Penomoran saluran juga ikut: line1 dan line2 dibuat, line1 dihapus, saluran baru memakai
# `line1` lagi.
def test_penomoran_memakai_nomor_kosong():
    """Nomor komponen yang dihapus dipakai lagi supaya nama tetap urut."""
    p = Proyek()
    b1 = p.tambah_node("bus", 0, 0)
    b2 = p.tambah_node("bus", 200, 0)
    b3 = p.tambah_node("bus", 400, 0)
    assert (b1, b2, b3) == ("bus1", "bus2", "bus3")

    # hapus bus tengah -> bus baru memakai nomor 2
    p.hapus_node(b2)
    assert p.tambah_node("bus", 200, 0) == "bus2"
    assert p.nodes["bus2"]["label"] == "Bus 2"

    # hapus bus pertama -> bus baru memakai nomor 1
    p.hapus_node("bus1")
    baru = p.tambah_node("bus", 0, 0)
    assert baru == "bus1"
    assert p.nodes[baru]["label"] == "Bus 1"
    assert sorted(k for k in p.nodes if k.startswith("bus")) == ["bus1", "bus2", "bus3"]

    # penomoran line ikut memakai nomor kosong
    l1 = p.tambah_link("bus2", "bus3")
    l2 = p.tambah_link("bus1", "bus2")
    assert (l1, l2) == ("line1", "line2")
    p.hapus_link(l1)
    assert p.tambah_link("bus1", "bus3") == "line1"
    assert p.links["line1"]["label"] == "Line 1"

    # Aturan yang sama diuji untuk beban (`load1`, `load2`), PV (`gen1` berlabel "PV 1"), dan
    # sambungan (`conn1`, `conn2`). Terakhir, setelah disimpan dan dimuat ke proyek lain,
    # penghapusan lalu penambahan tetap memakai nomor kosong.
    # komponen lain (beban / PV / grid) juga urut
    l3 = p.tambah_node("load", 0, 100)
    l4 = p.tambah_node("load", 0, 200)
    assert (l3, l4) == ("load1", "load2")
    p.hapus_node(l3)
    assert p.tambah_node("load", 0, 100) == "load1"
    g = p.tambah_node("gen", 0, 300)
    assert g == "gen1" and p.nodes[g]["label"] == "PV 1"

    # sambungan (conn) juga memakai nomor kosong
    c1 = p.tambah_link("bus3", "load1")
    c2 = p.tambah_link("bus3", "load2")
    assert (c1, c2) == ("conn1", "conn2")
    p.hapus_link(c1)
    assert p.tambah_link("bus2", "load1") == "conn1"

    # setelah disimpan dan dibuka, nomor kosong tetap dipakai lagi
    q = Proyek()
    q.isi_dari(p.to_dict())
    q.hapus_node("bus2")
    assert q.tambah_node("bus", 200, 0) == "bus2"


# `test_salin_parameter_line_ke_line_lain`: mengubah parameter Line 1 pada contoh 3-bus;
# `sejenis("line1")` harus `["line2"]`. Menyalin R, X, C, dan arus maks ke line2: hasil `1` komponen
# berubah, nilainya sama dengan sumber, tetapi panjang tidak ikut disalin (tetap 6 km). Menyalin
# lagi nilai yang sama menghasilkan `0`.
def test_salin_parameter_line_ke_line_lain():
    p = Proyek()
    contoh.isi_3bus(p)
    p.links["line1"]["params"].update(r_ohm_per_km=0.225, x_ohm_per_km=0.08,
                                      c_nf_per_km=264.0, max_i_ka=0.242, length_km=0.05)
    assert p.sejenis("line1") == ["line2"]
    n = p.salin_parameter("line1", ["line2"], ["r_ohm_per_km", "x_ohm_per_km",
                                               "c_nf_per_km", "max_i_ka"])
    assert n == 1
    l2 = p.links["line2"]["params"]
    assert (l2["r_ohm_per_km"], l2["x_ohm_per_km"], l2["max_i_ka"]) == (0.225, 0.08, 0.242)
    assert l2["length_km"] == 6.0          # panjang tidak ikut disalin
    # salin lagi nilai yang sama: tidak ada yang berubah
    assert p.salin_parameter("line1", ["line2"], ["r_ohm_per_km"]) == 0


# `test_salin_parameter_beda_tipe_ditolak_tanpa_mengubah_apa_pun`: menyalin ke tujuan campuran
# (`line2` dan `load1`) harus `ValueError`, dan parameter `line2` harus tetap seperti sebelumnya
# (sifat atomik).
def test_salin_parameter_beda_tipe_ditolak_tanpa_mengubah_apa_pun():
    p = Proyek()
    contoh.isi_3bus(p)
    sebelum = p.to_dict()["links"]["line2"]["params"].copy()
    try:
        p.salin_parameter("line1", ["line2", "load1"], ["r_ohm_per_km"])
    except ValueError:
        assert p.links["line2"]["params"] == sebelum
        return
    raise AssertionError("Salin ke komponen beda tipe seharusnya ditolak")


# `test_sejenis_dan_sambungan`: `sejenis("load1")` = `["load2"]`; sambungan (`conn1`) tidak punya
# parameter sehingga hasilnya kosong; id yang tidak ada juga kosong.
def test_sejenis_dan_sambungan():
    p = Proyek()
    contoh.isi_3bus(p)
    assert p.sejenis("load1") == ["load2"]
    assert p.sejenis("conn1") == []        # sambungan tidak punya parameter
    assert p.sejenis("tidak-ada") == []


# Blok `if __name__ == "__main__":` jalan bila file dieksekusi langsung: mengambil semua fungsi
# berawalan `test_` dari `globals()`, memanggilnya satu per satu, dan mencetak "lulus: nama". Tes
# yang gagal akan melempar pengecualian dan menghentikan eksekusi.
if __name__ == "__main__":
    for nama, fungsi in list(globals().items()):
        if nama.startswith("test_"):
            fungsi()
            print("lulus:", nama)
