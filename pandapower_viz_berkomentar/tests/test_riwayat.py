"""Tes riwayat undo / redo (tanpa GUI).  Jalankan: python -m tests.test_riwayat"""
# Docstring dan impor `contoh`, `Proyek`, `Riwayat`.
from app.inti import contoh
from app.inti.model import Proyek
from app.inti.riwayat import Riwayat


# `_langkah(p, r, aksi)`: menjalankan satu aksi pada proyek lalu mencatat keadaannya ke riwayat;
# mengembalikan hasil `catat` (True bila berubah).
def _langkah(p, r, aksi):
    aksi(p)
    return r.catat(p.to_dict())


# `test_undo_redo_berurutan`: riwayat dimulai dari proyek kosong, lalu menambah bus dan beban (2
# node; bisa undo, belum bisa redo). `undo` pertama memuat keadaan satu node (`bus1`) dan membuka
# redo; `undo` kedua mengembalikan proyek kosong; `undo` ketiga mengembalikan `None`. Dua `redo`
# mengembalikan `bus1` dan `load1`, `redo` berikutnya `None`.
def test_undo_redo_berurutan():
    p, r = Proyek(), Riwayat()
    r.mulai(p.to_dict())
    _langkah(p, r, lambda q: q.tambah_node("bus", 0, 0))
    _langkah(p, r, lambda q: q.tambah_node("load", 0, 100))
    assert len(p.nodes) == 2 and r.bisa_undo() and not r.bisa_redo()

    p.isi_dari(r.undo())
    assert list(p.nodes) == ["bus1"] and r.bisa_redo()
    p.isi_dari(r.undo())
    assert p.nodes == {} and not r.bisa_undo()
    assert r.undo() is None

    p.isi_dari(r.redo())
    p.isi_dari(r.redo())
    assert list(p.nodes) == ["bus1", "load1"] and r.redo() is None


# `test_perubahan_baru_menghapus_jalur_ulangi`: setelah undo, redo tersedia; begitu ada perubahan
# baru (menambah grid), redo hilang.
def test_perubahan_baru_menghapus_jalur_ulangi():
    p, r = Proyek(), Riwayat()
    r.mulai(p.to_dict())
    _langkah(p, r, lambda q: q.tambah_node("bus", 0, 0))
    p.isi_dari(r.undo())
    assert r.bisa_redo()
    _langkah(p, r, lambda q: q.tambah_node("grid", 0, -100))
    assert not r.bisa_redo()


# `test_keadaan_sama_tidak_dicatat_dan_nomor_id_ikut_kembali`: mencatat keadaan yang sama
# mengembalikan `False` dan tidak membuat langkah undo. Menambah `bus4` lalu undo menghilangkan
# `bus4`, dan penambahan bus berikutnya kembali bernama `bus4` (penghitung id ikut dipulihkan).
def test_keadaan_sama_tidak_dicatat_dan_nomor_id_ikut_kembali():
    p, r = Proyek(), Riwayat()
    contoh.isi_3bus(p)
    r.mulai(p.to_dict())
    assert r.catat(p.to_dict()) is False and not r.bisa_undo()
    _langkah(p, r, lambda q: q.tambah_node("bus", 900, 900))     # bus4
    p.isi_dari(r.undo())
    assert "bus4" not in p.nodes
    assert p.tambah_node("bus", 0, 0) == "bus4"                   # penomoran tidak bentrok


# `test_batas_riwayat_dan_salinan_terpisah`: dengan `batas=3`, setelah 6 langkah hanya 3 undo yang
# tersedia. Bagian kedua membuktikan salinan dalam: mengubah model setelah dicatat (`vn_kv = 99`)
# tidak mengubah keadaan tersimpan di riwayat (masih 20,0).
def test_batas_riwayat_dan_salinan_terpisah():
    p, r = Proyek(), Riwayat(batas=3)
    r.mulai(p.to_dict())
    for i in range(6):
        _langkah(p, r, lambda q, i=i: q.tambah_node("bus", i * 20, 0))
    jumlah = 0
    while r.undo() is not None:
        jumlah += 1
    assert jumlah == 3                                            # hanya 3 langkah terakhir
    # mengubah model setelah dicatat tidak merusak keadaan yang tersimpan
    p2, r2 = Proyek(), Riwayat()
    p2.tambah_node("bus", 0, 0)
    r2.mulai(p2.to_dict())
    p2.nodes["bus1"]["params"]["vn_kv"] = 99.0
    assert r2.kini["nodes"]["bus1"]["params"]["vn_kv"] == 20.0


# Blok eksekusi langsung.
if __name__ == "__main__":
    for nama, fungsi in list(globals().items()):
        if nama.startswith("test_"):
            fungsi()
            print("lulus:", nama)
