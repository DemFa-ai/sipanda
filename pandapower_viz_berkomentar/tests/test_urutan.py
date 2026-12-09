"""Tes urutan tampilan bus, saluran, dan trafo.  Jalankan: python -m tests.test_urutan"""
# Docstring dan impor `analisis`, `contoh`, `Proyek`.
from app.inti import analisis, contoh
from app.inti.model import Proyek


# `_label(p)`: pembantu yang mengubah hasil `urutan_bus` (id) menjadi pasangan `(label bus, label
# induk)`; induk `None` tetap `None`. `nama` adalah lambda satu baris.
def _label(p):
    nama = lambda i: p.nodes[i]["label"] if i else None
    return [(nama(b), nama(i)) for b, i in analisis.urutan_bus(p)]


# `_jaringan_gambar()`: membangun jaringan uji berbentuk "Grid - Bus 6 - Trafo - Bus 1 - Bus 2 - Bus
# 3 - Bus 4 - Bus 5". Bus 6 bertegangan 10 kV, lainnya 0,4 kV. Sambungan awal grid-bus6, bus6-trafo,
# trafo-bus1; lalu saluran bus1-bus2, saluran sementara bus1-bus3 yang dihapus, bus3-bus4,
# bus4-bus5, dan saluran baru bus2-bus3 yang memakai ulang nomor yang dihapus. Mengembalikan proyek,
# id trafo, dan daftar id saluran.
def _jaringan_gambar():
    """Grid - Bus 6 - Trafo - Bus 1 - Bus 2 - Bus 3 - Bus 4 - Bus 5.

    Line 2 dihapus lalu nomornya dipakai lagi oleh line baru, jadi penomoran
    tetap urut tanpa lubang.
    """
    p = Proyek()
    b = {i: p.tambah_node("bus", 0, 0, vn_kv=10.0 if i == 6 else 0.4) for i in range(1, 7)}
    g = p.tambah_node("grid", 0, 0)
    t = p.tambah_node("trafo", 0, 0)
    for a, z in ((g, b[6]), (b[6], t), (t, b[1])):
        p.tambah_link(a, z)
    l1 = p.tambah_link(b[1], b[2])
    hapus = p.tambah_link(b[1], b[3])
    l3 = p.tambah_link(b[3], b[4])
    l4 = p.tambah_link(b[4], b[5])
    p.hapus_link(hapus)
    l5 = p.tambah_link(b[2], b[3])
    return p, t, [l5, l4, l1, l3]


# `test_bus_mengikuti_jalur_dari_grid`: urutan bus harus Bus 6, 1, 2, 3, 4, 5 (mengikuti jalur dari
# grid, bukan nomor).
def test_bus_mengikuti_jalur_dari_grid():
    p, _t, _l = _jaringan_gambar()
    assert [b for b, _ in _label(p)] == ["Bus 6", "Bus 1", "Bus 2", "Bus 3", "Bus 4", "Bus 5"]


# `test_cabang_ditelusuri_sampai_ujung_dan_induk_benar`: pada contoh radial urutan dan induknya
# benar: Bus 110 kV (induk None), Bus 1 (induk Bus 110 kV), Bus 2 dan Bus 3 (induk Bus 1).
def test_cabang_ditelusuri_sampai_ujung_dan_induk_benar():
    p = Proyek()
    contoh.isi_radial(p)
    assert _label(p) == [("Bus 110 kV", None), ("Bus 1", "Bus 110 kV"),
                         ("Bus 2", "Bus 1"), ("Bus 3", "Bus 1")]


# `test_ring_tiap_bus_sekali`: pada jaringan cincin (ada siklus) tiap bus muncul tepat sekali: Bus
# 1, 2, 3.
def test_ring_tiap_bus_sekali():
    p = Proyek()
    contoh.isi_ring(p)
    assert [b for b, _ in _label(p)] == ["Bus 1", "Bus 2", "Bus 3"]


# `test_bus_terpisah_di_akhir`: bus yang tidak terhubung ke sumber ("Bus 0") ditaruh paling akhir
# dengan induk `None`.
def test_bus_terpisah_di_akhir():
    p = Proyek()
    contoh.isi_3bus(p)
    p.tambah_node("bus", 0, 0, label="Bus 0")
    assert _label(p)[-1] == ("Bus 0", None)


# `test_line_lalu_trafo_urut_nomor`: menambah "Trafo 10" dan "Trafo 2", lalu `urutan_cabang` harus
# menghasilkan semua saluran (Line 1 sampai 4) baru trafo, dengan urutan numerik (Trafo 2 sebelum
# Trafo 10), membuktikan `kunci_alami` bekerja.
def test_line_lalu_trafo_urut_nomor():
    p, t, lines = _jaringan_gambar()
    t10 = p.tambah_node("trafo", 0, 0, label="Trafo 10")
    t2 = p.tambah_node("trafo", 0, 0, label="Trafo 2")
    hasil = {"line": {i: {} for i in lines}, "trafo": {i: {} for i in (t10, t2, t)}}
    assert [n for n, _j, _h in analisis.urutan_cabang(p, hasil)] == [
        "Line 1", "Line 2", "Line 3", "Line 4", "Trafo 1", "Trafo 2", "Trafo 10"]


# Blok eksekusi langsung.
if __name__ == "__main__":
    for nama, fungsi in list(globals().items()):
        if nama.startswith("test_"):
            fungsi()
            print("lulus:", nama)
