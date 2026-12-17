"""Tes analisis bahasa awam. Memakai hasil buatan tangan, jadi tidak butuh pandapower.

Jalankan dari folder utama proyek:  python -m tests.test_analisis   atau   pytest
"""
# Docstring: tes analisis memakai hasil buatan tangan, jadi tidak butuh pandapower. Impor
# `analisis`, `contoh`, `Proyek`.
from app.inti import analisis, contoh
from app.inti.model import Proyek


# `_hasil_3bus(...)`: pabrik data uji berbentuk kamus `hasil` persis seperti keluaran engine untuk
# contoh 3-bus (id `bus1..3`, `line1..2`, `grid1`, `gen1`). Parameter bawaan memicu skenario "Bus 3
# tegangan 0,933 dan Line 1 85 %". Rugi dihitung dari selisih pembangkitan dan beban 5,5 MW;
# ringkasan dibuat konsisten (vmin/vmaks, loading maks, rugi persen).
def _hasil_3bus(v2=0.955, v3=0.933, load1=85.0, load2=41.0, grid_mw=5.15, gen_mw=0.5):
    """Hasil buatan untuk contoh.isi_3bus (id: bus1..3, line1..2, grid1, gen1)."""
    beban = 5.5
    rugi_kw = (grid_mw + gen_mw - beban) * 1000
    return {
        "bus": {"bus1": {"vm": 1.0, "va": 0.0}, "bus2": {"vm": v2, "va": -1.2},
                "bus3": {"vm": v3, "va": -2.1}},
        "line": {
            "line1": {"loading": load1, "p_mw": 5.0, "q_mvar": 1.7, "rugi_kw": 110.0,
                      "i_ka": 0.153},
            "line2": {"loading": load2, "p_mw": 2.0, "q_mvar": 0.8, "rugi_kw": 40.0,
                      "i_ka": 0.074},
        },
        "trafo": {},
        "grid": {"grid1": {"p_mw": grid_mw, "q_mvar": 1.9}},
        "gen": {"gen1": {"p_mw": gen_mw, "q_mvar": 0.0}},
        "load": {},
        "ringkas": {
            "vmin": min(1.0, v2, v3), "vmaks": max(1.0, v2, v3),
            "loading_maks": max(load1, load2), "rugi_total_kw": rugi_kw,
            "rugi_persen": rugi_kw / 1000 / (grid_mw + gen_mw) * 100,
            "beban_mw": beban, "gen_mw": gen_mw, "grid_mw": grid_mw, "grid_mvar": 1.9,
        },
    }


# `_proyek()` membuat `Proyek` contoh 3-bus untuk dipasangkan dengan hasil buatan.
def _proyek():
    p = Proyek()
    contoh.isi_3bus(p)
    return p


# `test_angka_koma_indonesia`: memeriksa format angka: 0,9334 dengan 3 desimal menjadi "0,933" (koma
# desimal), `None` menjadi "-", -0,0001 menjadi "0,00" (tidak muncul "-0,00"), dan satuan
# ditambahkan setelah spasi ("12,5 kW").
def test_angka_koma_indonesia():
    assert analisis.angka(0.9334, 3) == "0,933"
    assert analisis.angka(None) == "-"
    assert analisis.angka(-0.0001, 2) == "0,00"
    assert analisis.angka(12.5, 1, "kW") == "12,5 kW"


# `test_bus_di_luar_batas_dan_saluran_hampir_penuh`: laporan berlevel `peringatan` berstatus "Perlu
# perhatian"; judul memuat "1 bus di luar batas tegangan" dan "1 elemen hampir penuh"; temuan memuat
# judul spesifik "Tegangan Bus 3 terlalu rendah" dan "Saluran Line 1 hampir penuh". Penjelasan
# tegangan memuat "0,933 pu" dan "18,66 kV" (0,933 × 20 kV), selalu ada saran, dan menyebut beban
# 2,50 MW tanpa memasukkan nama beban ke judul.
def test_bus_di_luar_batas_dan_saluran_hampir_penuh():
    lap = analisis.analisis(_proyek(), _hasil_3bus())
    assert lap.level == "peringatan"
    assert lap.status == "Perlu perhatian"
    assert "1 bus di luar batas tegangan" in lap.judul
    assert "1 elemen hampir penuh" in lap.judul
    judul_temuan = [t.judul for t in lap.temuan]
    assert "Tegangan Bus 3 terlalu rendah" in judul_temuan
    assert "Saluran Line 1 hampir penuh" in judul_temuan
    tegangan = next(t for t in lap.temuan if t.kategori == "tegangan")
    assert "0,933 pu" in tegangan.penjelasan
    assert "18,66 kV" in tegangan.penjelasan          # 0,933 x 20 kV
    assert tegangan.saran                              # selalu ada saran
    assert "Load 2" not in tegangan.judul and "2,50 MW" in tegangan.penjelasan


# `test_urutan_temuan_paling_parah_di_atas`: dengan Line 1 120 %, urutan level temuan harus menurun
# (`sorted(..., reverse=True)`), level laporan `bahaya`, dan judul "1 elemen kelebihan beban".
def test_urutan_temuan_paling_parah_di_atas():
    lap = analisis.analisis(_proyek(), _hasil_3bus(load1=120.0))
    level = [analisis.URUT_LEVEL[t.level] for t in lap.temuan]
    assert level == sorted(level, reverse=True)
    assert lap.level == "bahaya"
    assert "1 elemen kelebihan beban" in lap.judul


# `test_tegangan_kritis_menjadi_bahaya`: Bus 3 0,88 pu (di bawah batas kritis) menghasilkan temuan
# tegangan berlevel `bahaya`. `next(...)` mengambil temuan pertama yang cocok.
def test_tegangan_kritis_menjadi_bahaya():
    lap = analisis.analisis(_proyek(), _hasil_3bus(v3=0.88))
    t = next(t for t in lap.temuan if t.kategori == "tegangan")
    assert t.level == "bahaya"


# `test_tegangan_tinggi_menyebut_pv`: Bus 3 1,07 pu menghasilkan judul "terlalu tinggi" dan
# penjelasan menyebut PV (karena ada PV di bus itu).
def test_tegangan_tinggi_menyebut_pv():
    lap = analisis.analisis(_proyek(), _hasil_3bus(v3=1.07))
    t = next(t for t in lap.temuan if t.kategori == "tegangan")
    assert "terlalu tinggi" in t.judul
    assert "PV" in t.penjelasan


# `test_semua_aman`: kondisi aman menghasilkan level `ok`, status "Aman", tepat satu temuan
# berkategori `aman`, dan judul berisi "dalam batas aman".
def test_semua_aman():
    lap = analisis.analisis(_proyek(), _hasil_3bus(v2=0.99, v3=0.98, load1=40, load2=30))
    assert lap.level == "ok"
    assert lap.status == "Aman"
    assert len(lap.temuan) == 1 and lap.temuan[0].kategori == "aman"
    assert "dalam batas aman" in lap.judul


# `test_daya_balik_ke_grid_jadi_info`: grid -0,5 MW (menerima) dan PV 6,05 MW menghasilkan temuan
# kategori `balik` berlevel `info`, dan kalimat aliran memuat kata "menerima".
def test_daya_balik_ke_grid_jadi_info():
    lap = analisis.analisis(_proyek(), _hasil_3bus(v2=0.99, v3=0.98, load1=40, load2=30,
                                                   grid_mw=-0.5, gen_mw=6.05))
    assert any(t.kategori == "balik" and t.level == "info" for t in lap.temuan)
    assert any("menerima" in b for b in lap.aliran)


# `test_rugi_tinggi`: rugi 7 % (di atas 5 %) menghasilkan temuan `rugi` berlevel `peringatan`.
def test_rugi_tinggi():
    h = _hasil_3bus(v2=0.99, v3=0.98, load1=40, load2=30)
    h["ringkas"]["rugi_persen"] = 7.0
    lap = analisis.analisis(_proyek(), h)
    assert any(t.kategori == "rugi" and t.level == "peringatan" for t in lap.temuan)


# `test_aliran_dan_kartu`: kalimat aliran memuat "Grid menyuplai 5,15 MW", bus tegangan terendah
# "Bus 3", dan elemen paling terbebani "Line 1". Judul keempat kartu harus berurutan: V min, Loading
# maks, Rugi daya, Dari grid.
def test_aliran_dan_kartu():
    lap = analisis.analisis(_proyek(), _hasil_3bus())
    teks = " ".join(lap.aliran)
    assert "Grid menyuplai 5,15 MW" in teks
    assert "Bus dengan tegangan terendah: Bus 3" in teks
    assert "Elemen paling terbebani: Line 1" in teks
    judul_kartu = [k[0] for k in lap.kartu]
    assert judul_kartu == ["V min", "Loading maks", "Rugi daya", "Dari grid"]


# `test_kartu_dan_penjelasan_komponen`: `kartu_komponen` untuk bus3 menghasilkan kartu pertama
# "Tegangan" bernilai "0,933 pu"; untuk line1 "85,0 %"; tanpa hasil (`{}`) daftar kosong. `jelaskan`
# bus3 punya penjelasan level `peringatan`, line1 memuat "Hampir penuh", dan tanpa hasil ada ajakan
# menekan Run.
def test_kartu_dan_penjelasan_komponen():
    p, h = _proyek(), _hasil_3bus()
    kartu = analisis.kartu_komponen(p, "node", "bus3", h)
    assert kartu[0][0] == "Tegangan" and kartu[0][1] == "0,933 pu"
    kartu_line = analisis.kartu_komponen(p, "link", "line1", h)
    assert kartu_line[0][1] == "85,0 %"
    assert analisis.kartu_komponen(p, "node", "bus3", {}) == []

    teks = analisis.jelaskan(p, "node", "bus3", h)
    assert any(level == "peringatan" for _t, level in teks)
    teks_line = analisis.jelaskan(p, "link", "line1", h)
    assert any("Hampir penuh" in t for t, _l in teks_line)
    # tanpa hasil: ada ajakan menekan Run
    assert any("Run" in t for t, _l in analisis.jelaskan(p, "node", "bus3", {}))


# `test_html_dan_teks_memuat_isi`: HTML memuat judul, nama bus, dan "Istilah singkat"; teks memuat
# "[PERINGATAN]" dan "Saran:". Uji keamanan: nama bus berisi karakter khusus `Bus <3> & co` harus
# di-escape menjadi `Bus &lt;3&gt; &amp; co` agar tidak merusak HTML.
def test_html_dan_teks_memuat_isi():
    lap = analisis.analisis(_proyek(), _hasil_3bus())
    html = analisis.ke_html(lap, "Laporan uji", terang=True)
    assert "Laporan uji" in html and "Bus 3" in html and "Istilah singkat" in html
    teks = analisis.ke_teks(lap, "Laporan uji")
    assert "[PERINGATAN]" in teks and "Saran:" in teks
    # karakter khusus di nama tidak merusak HTML
    p = _proyek()
    p.nodes["bus3"]["label"] = "Bus <3> & co"
    html2 = analisis.ke_html(analisis.analisis(p, _hasil_3bus()))
    assert "Bus &lt;3&gt; &amp; co" in html2


# `test_laporan_html_memuat_bagian_baru`: HTML lengkap harus memuat semua bab (Neraca daya, Tegangan
# tiap bus, Loading, Temuan dan saran, Istilah singkat, Diagram jaringan), gambar data URI, dan nama
# proyek ter-escape. Tanpa gambar bab diagram tidak muncul, dan tidak ada emoji peringatan di
# laporan.
def test_laporan_html_memuat_bagian_baru():
    lap = analisis.analisis(_proyek(), _hasil_3bus())
    html = analisis.ke_html(lap, "Laporan analisis jaringan: Proyek <A>", terang=True,
                            waktu="28 November 2026, 15.58", gambar_png="QUJD")
    for teks in ("Neraca daya", "Tegangan tiap bus", "Loading saluran dan trafo",
                 "Temuan dan saran", "Istilah singkat", "Diagram jaringan",
                 "data:image/png;base64,QUJD", "Proyek <b>Proyek &lt;A&gt;</b>"):
        assert teks in html, teks
    # tanpa gambar, bagian diagram tidak muncul
    assert "Diagram jaringan" not in analisis.ke_html(lap, terang=True)
    # tidak ada emoji peringatan di laporan
    assert "⚠" not in html and "✖" not in html


# `test_data_visual_untuk_panel`: `visual["bus"]` berurutan Bus 1, 2, 3; `visual["elemen"]` =
# loading Line 1 85 dan Line 2 41; angka neraca benar; `aliran_inti` memuat kalimat grid dan "hilang
# sebagai panas" tetapi tidak kalimat tegangan terendah/paling terbebani (sudah tergambar di
# grafik), dan lebih pendek dari `lap.aliran`.
def test_data_visual_untuk_panel():
    lap = analisis.analisis(_proyek(), _hasil_3bus())
    v = lap.visual
    assert [n for n, _ in v["bus"]] == ["Bus 1", "Bus 2", "Bus 3"]
    assert dict(v["elemen"]) == {"Line 1": 85.0, "Line 2": 41.0}
    assert v["grid_mw"] == 5.15 and v["gen_mw"] == 0.5 and v["beban_mw"] == 5.5
    inti = " ".join(v["aliran_inti"])
    assert "Grid menyuplai 5,15 MW" in inti and "hilang sebagai panas" in inti
    # kalimat yang sudah tergambar di grafik tidak diulang
    assert "tegangan terendah" not in inti and "paling terbebani" not in inti
    assert len(lap.aliran) > len(v["aliran_inti"])


# `test_warna_html_mengikuti_tema_dan_ekspor_selalu_terang`: dengan tema malam, `ke_html(lap)`
# memuat warna kartu palet NEON dan `ke_html(lap, terang=True)` memuat warna kartu palet TERANG.
# Blok `finally` mengembalikan tema ke malam agar tes lain tidak terpengaruh.
def test_warna_html_mengikuti_tema_dan_ekspor_selalu_terang():
    from app import tema
    lap = analisis.analisis(_proyek(), _hasil_3bus())
    try:
        tema.set_mode("malam")
        gelap = analisis.ke_html(lap)
        terang = analisis.ke_html(lap, terang=True)
        assert tema.hex_warna(tema.NEON["kartu"]) in gelap
        assert tema.hex_warna(tema.TERANG["kartu"]) in terang
    finally:
        tema.set_mode("malam")


# Blok eksekusi langsung untuk semua fungsi `test_`.
if __name__ == "__main__":
    for nama, fungsi in list(globals().items()):
        if nama.startswith("test_"):
            fungsi()
            print("lulus:", nama)
