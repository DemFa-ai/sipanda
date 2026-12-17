"""Tes engine tanpa GUI.

Tes validasi tidak butuh pandapower. Tes power flow butuh pandapower dan dilewati
otomatis jika paketnya belum terpasang.

Jalankan dari folder utama proyek:
    python -m tests.test_engine
atau, jika pytest terpasang:
    pytest
"""
# Docstring dan impor. Tes validasi tidak butuh pandapower; tes power flow dilewati otomatis bila
# paket belum terpasang. `unittest` dipakai hanya untuk `SkipTest`. Impor `contoh`, `engine`, dan
# `Proyek`.
import unittest

from app.inti import contoh, engine
from app.inti.model import Proyek


# `_butuh_pandapower()`: mencoba `import pandapower`; bila `ImportError`, melempar
# `unittest.SkipTest`, yang oleh runner dicatat sebagai "dilewati", bukan "gagal". Komentar `noqa:
# F401` mematikan peringatan "impor tak dipakai" dari linter.
def _butuh_pandapower():
    try:
        import pandapower  # noqa: F401
    except ImportError:
        raise unittest.SkipTest("pandapower belum terpasang")


# `test_tanpa_grid_ditolak`: proyek hanya berisi satu bus tanpa Grid. `engine.jalankan` harus
# mengembalikan `ok=False` dan pesan yang menyebut "Grid". `_` mengabaikan elemen ketiga (hasil).
# ── validasi (tanpa pandapower) ───────────────────────────────────────────
def test_tanpa_grid_ditolak():
    p = Proyek()
    p.tambah_node("bus", 0, 0)
    ok, pesan, _ = engine.jalankan(p)
    assert not ok
    assert "Grid" in pesan


# `test_bus_terisolasi_ditolak`: dua bus, hanya satu yang tersambung ke grid. Harus ditolak dengan
# pesan berisi "tidak terhubung" (bus kedua terisolasi).
def test_bus_terisolasi_ditolak():
    p = Proyek()
    b1 = p.tambah_node("bus", 0, 0)
    p.tambah_node("bus", 200, 0)
    g = p.tambah_node("grid", 0, -100)
    p.tambah_link(g, b1)
    ok, pesan, _ = engine.jalankan(p)
    assert not ok
    assert "tidak terhubung" in pesan


# `test_grid_tanpa_bus_ditolak`: grid tidak disambungkan ke bus. `validasi` harus memuat pesan
# "tepat satu bus". `any(... for g in ...)` benar bila ada satu pesan yang cocok.
def test_grid_tanpa_bus_ditolak():
    p = Proyek()
    p.tambah_node("bus", 0, 0)
    p.tambah_node("grid", 0, -100)
    assert any("tepat satu bus" in g for g in engine.validasi(p))


# `test_line_beda_tegangan_ditolak`: saluran menghubungkan bus 20 kV dan 0,4 kV tanpa trafo; pesan
# harus menyarankan "pakai trafo".
def test_line_beda_tegangan_ditolak():
    p = Proyek()
    g = p.tambah_node("grid", 0, -100)
    b1 = p.tambah_node("bus", 0, 0, vn_kv=20.0)
    b2 = p.tambah_node("bus", 0, 200, vn_kv=0.4)
    p.tambah_link(g, b1)
    p.tambah_link(b1, b2)
    assert any("pakai trafo" in g for g in engine.validasi(p))


# `test_trafo_vk_harus_lebih_besar_dari_vkr`: trafo dengan vk 1 % dan vkr 2 % (tidak masuk akal
# secara fisik) harus memunculkan pesan "vk harus lebih besar dari vkr".
def test_trafo_vk_harus_lebih_besar_dari_vkr():
    p = Proyek()
    g = p.tambah_node("grid", 0, -100)
    b1 = p.tambah_node("bus", 0, 0, vn_kv=20.0)
    b2 = p.tambah_node("bus", 0, 200, vn_kv=0.4)
    t = p.tambah_node("trafo", 0, 100, vk_percent=1.0, vkr_percent=2.0)
    p.tambah_link(g, b1)
    p.tambah_link(b1, t)
    p.tambah_link(t, b2)
    assert any("vk harus lebih besar dari vkr" in g for g in engine.validasi(p))


# `test_contoh_lolos_validasi`: ketiga jaringan contoh harus lolos validasi (daftar galat kosong).
# Argumen kedua `assert` (`isi.__name__`) dicetak bila gagal untuk menunjukkan contoh yang
# bermasalah.
def test_contoh_lolos_validasi():
    for isi in (contoh.isi_3bus, contoh.isi_radial, contoh.isi_ring):
        p = Proyek()
        isi(p)
        assert engine.validasi(p) == [], isi.__name__


# `test_3bus_konvergen` (butuh pandapower): menjalankan power flow contoh 3-bus. Memastikan sukses,
# himpunan id bus dan grid benar, daya grid positif, rugi tidak negatif, dan keseimbangan daya: grid
# + PV - beban - rugi (MW) harus hampir nol (toleransi 1e-6).
# ── power flow (butuh pandapower) ─────────────────────────────────────────
def test_3bus_konvergen():
    _butuh_pandapower()
    p = Proyek()
    contoh.isi_3bus(p)
    ok, pesan, hasil = engine.jalankan(p)
    assert ok, pesan
    assert set(hasil["bus"]) == {"bus1", "bus2", "bus3"}
    assert set(hasil["grid"]) == {"grid1"}
    r = hasil["ringkas"]
    assert r["grid_mw"] > 0 and r["rugi_total_kw"] >= 0
    # keseimbangan daya: pembangkitan = beban + rugi
    assert abs(r["grid_mw"] + r["gen_mw"] - r["beban_mw"] - r["rugi_total_kw"] / 1000) < 1e-6


# `test_radial_konvergen`: contoh radial konvergen, ada 4 bus, tegangan minimum antara 0,9 dan 1,05,
# rugi dan beban sesuai, dan tepat satu trafo.
def test_radial_konvergen():
    _butuh_pandapower()
    p = Proyek()
    contoh.isi_radial(p)
    ok, pesan, hasil = engine.jalankan(p)
    assert ok, pesan
    assert set(hasil["bus"]) == {"bus1", "bus2", "bus3", "bus4"}
    assert 0.9 < hasil["ringkas"]["vmin"] <= 1.05
    assert hasil["ringkas"]["rugi_total_kw"] >= 0
    assert hasil["ringkas"]["beban_mw"] > 0
    assert len(hasil["trafo"]) == 1


# `test_ring_konvergen`: contoh ring konvergen dan menghasilkan 3 saluran.
def test_ring_konvergen():
    _butuh_pandapower()
    p = Proyek()
    contoh.isi_ring(p)
    ok, pesan, hasil = engine.jalankan(p)
    assert ok, pesan
    assert len(hasil["line"]) == 3


# Blok eksekusi langsung: menjalankan semua tes; `SkipTest` ditangkap dan dicetak "lewati" (tidak
# menghentikan program).
if __name__ == "__main__":
    for nama, fungsi in list(globals().items()):
        if nama.startswith("test_"):
            try:
                fungsi()
                print("lulus:", nama)
            except unittest.SkipTest as s:
                print("lewati:", nama, "-", s)
