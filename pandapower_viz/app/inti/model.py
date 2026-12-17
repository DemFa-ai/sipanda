"""Model data proyek (tanpa GUI). Seluruh isinya bisa disimpan ke JSON.

Struktur:
  nodes[id] = {id, tipe, label, x, y, params}   tipe: bus | grid | load | gen | trafo
  links[id] = {id, tipe, label, dari, ke, params, port_dari?, port_ke?}
              tipe: line (bus-bus) | sambung

port_dari / port_ke bersifat opsional: titik sambung yang dipilih pengguna
(mis. "atas:2" pada bus atau "kanan" pada komponen lain). Jika tidak ada,
kanvas memilih port kosong secara otomatis.

Koordinat x, y adalah titik TENGAH simbol di kanvas.

Versi file:
  1  sumber (slack) berupa centang pada bus; x, y = pojok kiri-atas kotak
  2  sumber berupa komponen Grid tersendiri; x, y = titik tengah
"""
# Docstring modul (teks di antara tiga tanda kutip di awal file). Python menyimpannya sebagai
# dokumentasi modul; tidak dieksekusi. Isinya menjelaskan bentuk data: `nodes` adalah kamus (dict)
# berisi komponen bertitik (bus, grid, load, gen, trafo), `links` adalah kamus berisi penghubung
# (`line` = saluran bus-ke-bus, `sambung` = sambungan komponen ke bus). `port_dari`/`port_ke`
# opsional: titik sambung yang dipilih pengguna di tepi simbol. Koordinat x, y adalah titik tengah
# simbol. Ada dua versi format file: versi 1 memakai centang "slack" pada bus, versi 2 memakai
# komponen Grid tersendiri.
#
# Mengimpor tiga modul bawaan Python: `copy` (menyalin objek secara dalam / deep copy), `json`
# (baca-tulis format JSON), `re` (ekspresi reguler untuk mencocokkan pola teks). `VERSI = 2` adalah
# nomor versi format file yang ditulis aplikasi ini.
import copy
import json
import re

VERSI = 2

# `SPEC`: kamus yang mendefinisikan parameter tiap tipe komponen. Setiap parameter berupa tuple tiga
# isi: (nama internal, label yang tampil di panel, nilai awal). Contoh `bus`: `vn_kv` = tegangan
# nominal 20 kV dan `lebar` = lebar gambar batang bus 240 px. `grid`: `vm_pu` = tegangan sumber 1,0
# per-unit. `load` dan `gen`: daya aktif P (MW) dan reaktif Q (MVAr). `trafo`: daya nominal
# `sn_mva`, tegangan hubung singkat `vk_percent`, dan komponen resistifnya `vkr_percent`. `line`:
# panjang (km), resistansi R, reaktansi X (ohm/km), kapasitansi C (nF/km), dan arus maksimum (kA).
# Komentar di baris 44-45 menjelaskan: tipe nilai awal menentukan jenis input di panel (bool jadi
# kotak centang, float jadi kotak angka). `SPEC` dipakai banyak modul lain (panel properti, dialog
# salin, engine).
# (nama parameter, label di panel, nilai awal). Tipe nilai awal menentukan jenis input:
# bool -> kotak centang, float -> kotak angka.
SPEC = {
    "bus": [
        ("vn_kv", "Tegangan nominal (kV)", 20.0),
        ("lebar", "Lebar gambar (px)", 240.0),
    ],
    "grid": [
        ("vm_pu", "Tegangan sumber (pu)", 1.0),
    ],
    "load": [
        ("p_mw", "P (MW)", 0.5),
        ("q_mvar", "Q (MVAr)", 0.1),
    ],
    "gen": [
        ("p_mw", "P (MW)", 1.0),
        ("q_mvar", "Q (MVAr)", 0.0),
    ],
    "trafo": [
        ("sn_mva", "Daya nominal (MVA)", 10.0),
        ("vk_percent", "vk (%)", 6.0),
        ("vkr_percent", "vkr (%)", 0.5),
    ],
    "line": [
        ("length_km", "Panjang (km)", 1.0),
        ("r_ohm_per_km", "R (ohm/km)", 0.3),
        ("x_ohm_per_km", "X (ohm/km)", 0.1),
        ("c_nf_per_km", "C (nF/km)", 10.0),
        ("max_i_ka", "Arus maks (kA)", 0.4),
    ],
}

# Konstanta pendukung. `PREFIX` = awalan nama otomatis ("Bus 1", "PV 2", ...). `NAMA_TIPE` = nama
# tipe yang ramah dibaca pengguna (ditampilkan di panel). `TIPE_NODE = tuple(PREFIX)` membuat tuple
# dari kunci `PREFIX`, yaitu ("bus","grid","load","gen","trafo"), daftar tipe yang boleh menjadi
# node. `BATAS_SAMBUNGAN` = jumlah sambungan maksimum per komponen: grid, beban, dan PV hanya 1
# sambungan, trafo 2 (sisi tegangan tinggi dan rendah). Bus tidak dibatasi.
PREFIX = {"bus": "Bus", "grid": "Grid", "load": "Load", "gen": "PV", "trafo": "Trafo"}
NAMA_TIPE = {
    "bus": "Bus",
    "grid": "Grid (sumber)",
    "load": "Beban",
    "gen": "PV / Generator",
    "trafo": "Trafo",
    "line": "Line (saluran)",
    "sambung": "Sambungan",
}
TIPE_NODE = tuple(PREFIX)
BATAS_SAMBUNGAN = {"grid": 1, "load": 1, "gen": 1, "trafo": 2}


# `param_default(tipe)` mengembalikan kamus parameter beserta nilai awalnya untuk satu tipe. Isinya
# *dict comprehension*: untuk tiap tuple `(kunci, _label, awal)` di `SPEC[tipe]` dibuat pasangan
# `kunci: awal`. Tanda `_label` berarti nilainya sengaja tidak dipakai.
def param_default(tipe):
    return {kunci: awal for kunci, _label, awal in SPEC[tipe]}


# `_migrasi(data)` mengubah data file lama ke format versi sekarang tanpa menyentuh data asli.
# Awalan `_` berarti fungsi internal modul. Baris 110 membaca versi data (jika tidak ada dianggap
# 1). Baris 111-114: bila versi file lebih baru dari aplikasi (`versi > VERSI`), dilempar
# `ValueError` agar pengguna tahu file tidak bisa dibuka. Baris 115 membuat salinan dalam supaya
# data asli aman. Baris 116 memastikan ada kunci `"hitung"` (penghitung nomor) dan mengambilnya.
# Baris 117 mengambil `nodes` dan `links`.
def _migrasi(data):
    """Ubah data dari versi lama ke versi sekarang. Data asli tidak diubah."""
    versi = data.get("versi", 1)
    if versi > VERSI:
        raise ValueError(
            f"File dibuat oleh versi aplikasi yang lebih baru (versi data {versi})."
        )
    data = copy.deepcopy(data)
    hitung = data.setdefault("hitung", {})
    nodes, links = data["nodes"], data["links"]

    # Blok migrasi dari versi 1 ke 2 (hanya jalan jika `versi < 2`). Baris 129-131: x dan y lama
    # adalah pojok kiri-atas kotak, jadi digeser +75 dan +25 agar menjadi titik tengah. Baris
    # 133-148: untuk tiap bus, `p.pop("slack", False)` mengambil sekaligus menghapus centang slack,
    # dan `p.pop("vm_pu", 1.0)` mengambil tegangan sumber lama. Jika bus itu slack, dibuatlah
    # komponen Grid baru: penghitung `hitung["grid"]` dinaikkan, id dibentuk (`grid1`, `grid2`,
    # ...), ditaruh 100 px di atas bus, membawa `vm_pu` lama. Lalu dibuat penghubung `sambung`
    # (`conn1`, ...) dari grid ke bus itu. `list(nodes.items())` dipakai agar kamus boleh bertambah
    # saat diulang. Baris 149 menandai data sebagai versi 2.
    if versi < 2:
        # titik pojok kiri-atas kotak lama -> titik tengah simbol baru
        for n in nodes.values():
            n["x"] += 75
            n["y"] += 25
        # bus bertanda slack -> bus biasa + komponen Grid di atasnya
        for nid, n in list(nodes.items()):
            if n["tipe"] != "bus":
                continue
            p = n["params"]
            adalah_slack = p.pop("slack", False)
            vm = p.pop("vm_pu", 1.0)
            if adalah_slack:
                hitung["grid"] = hitung.get("grid", 0) + 1
                gid = f"grid{hitung['grid']}"
                nodes[gid] = {"id": gid, "tipe": "grid", "label": "Grid",
                              "x": n["x"], "y": n["y"] - 100,
                              "params": {"vm_pu": vm}}
                hitung["conn"] = hitung.get("conn", 0) + 1
                cid = f"conn{hitung['conn']}"
                links[cid] = {"id": cid, "tipe": "sambung", "label": "",
                              "dari": gid, "ke": nid, "params": {}}
        data["versi"] = 2

    # Melengkapi parameter yang belum ada (file lama atau parameter baru ditambahkan di versi
    # aplikasi baru). Untuk tiap node: ambil parameter default tipenya, `isi.update(n["params"])`
    # menimpa default dengan nilai yang sudah tersimpan, lalu hasilnya dipasang kembali. Untuk tiap
    # link bertipe `line` dilakukan hal yang sama. Terakhir `return data` mengembalikan data yang
    # sudah dimigrasi.
    # lengkapi parameter yang belum ada (file lama / parameter baru)
    for n in nodes.values():
        isi = param_default(n["tipe"])
        isi.update(n["params"])
        n["params"] = isi
    for l in links.values():
        if l["tipe"] == "line":
            isi = param_default("line")
            isi.update(l["params"])
            l["params"] = isi
    return data


# Kelas `Proyek` adalah inti model data. `__init__` (konstruktor) memanggil `kosongkan()`.
# `kosongkan()` membuat tiga atribut kosong: `nodes`, `links`, dan `_hitung` (penghitung nomor untuk
# kompatibilitas file lama).
class Proyek:
    def __init__(self):
        self.kosongkan()

    def kosongkan(self):
        self.nodes = {}
        self.links = {}
        self._hitung = {}

    # `_nomor(jenis)` mencari nomor terkecil yang belum dipakai untuk jenis tertentu. Baris 194
    # membuat pola regex `^jenis(\d+)$`, misalnya `^bus(\d+)$` yang cocok dengan "bus3" dan
    # menangkap angkanya. `re.escape` menjamin karakter khusus dianggap huruf biasa. Baris 195-200:
    # kumpulkan semua nomor yang sudah dipakai dari kunci `nodes` dan `links`. Baris 201-203: cari
    # nomor dari 1 ke atas sampai ketemu yang kosong, sehingga setelah "Bus 1" dihapus, bus baru
    # kembali menjadi "Bus 1". Baris 205 memperbarui penghitung `_hitung` agar file tetap aman
    # dibuka aplikasi versi lama. Baris 206 mengembalikan nomor.
    def _nomor(self, jenis):
        """Nomor terkecil yang belum dipakai.

        Nomor milik komponen yang sudah dihapus dipakai lagi, sehingga penamaan
        tetap urut (mis. hapus Bus 1 lalu tambah bus baru -> tetap Bus 1).
        """
        pola = re.compile(rf"^{re.escape(jenis)}(\d+)$")
        dipakai = set()
        for kumpulan in (self.nodes, self.links):
            for kunci in kumpulan:
                cocok = pola.match(kunci)
                if cocok:
                    dipakai.add(int(cocok.group(1)))
        n = 1
        while n in dipakai:
            n += 1
        # simpan counter lama tetap naik supaya file tetap aman dibuka versi lama
        self._hitung[jenis] = max(self._hitung.get(jenis, 0), n)
        return n

    # `tambah_node(tipe, x, y, label=None, params)` menambah komponen. Baris 216-217 menolak tipe
    # tak dikenal. Baris 218-219 mengambil nomor dan menyusun id (mis. `load2`). Baris 220-221:
    # ambil parameter default lalu timpa dengan `params` yang diberikan pemanggil (`params`
    # menampung argumen bernama bebas). Baris 222-229 menyimpan kamus node: `id`, `tipe`, `label`
    # (kalau tidak diberikan dipakai awalan + nomor, mis. "PV 1"), `x`/`y` yang dipaksa menjadi
    # `float`, dan `params`. Baris 230 mengembalikan id baru.
    # ── node ──────────────────────────────────────────────────────────────
    def tambah_node(self, tipe, x, y, label=None, **params):
        if tipe not in TIPE_NODE:
            raise ValueError(f"Tipe komponen tidak dikenal: {tipe}")
        n = self._nomor(tipe)
        nid = f"{tipe}{n}"
        isi = param_default(tipe)
        isi.update(params)
        self.nodes[nid] = {
            "id": nid,
            "tipe": tipe,
            "label": label or f"{PREFIX[tipe]} {n}",
            "x": float(x),
            "y": float(y),
            "params": isi,
        }
        return nid

    # `hapus_node(nid)` menghapus node. Pertama semua link yang menyentuh node itu dihapus (baris
    # 236-237, `pop(lid, None)` tidak error bila id sudah tidak ada), baru kemudian node-nya
    # dihapus. Urutan ini mencegah link menggantung ke node yang sudah tidak ada.
    def hapus_node(self, nid):
        for lid in [l["id"] for l in self._link_node(nid)]:
            self.links.pop(lid, None)
        self.nodes.pop(nid, None)

    # `_link_node(nid)` mengembalikan semua link yang salah satu ujungnya (`dari` atau `ke`) adalah
    # `nid`. `bus_terhubung(nid)` mengembalikan daftar id bus yang tersambung langsung ke komponen
    # itu: untuk tiap link, tentukan ujung yang bukan dirinya (`lain`), lalu masukkan ke hasil kalau
    # ujung itu bertipe `bus`.
    # ── link ──────────────────────────────────────────────────────────────
    def _link_node(self, nid):
        return [l for l in self.links.values() if nid in (l["dari"], l["ke"])]

    def bus_terhubung(self, nid):
        """Daftar id bus yang tersambung langsung ke komponen ini."""
        hasil = []
        for l in self._link_node(nid):
            lain = l["ke"] if l["dari"] == nid else l["dari"]
            if self.nodes[lain]["tipe"] == "bus":
                hasil.append(lain)
        return hasil

    # `komponen_di_bus(bus_id, tipe)` mencari semua node bertipe tertentu (mis. `load`) yang
    # tersambung ke bus tertentu. Memakai *list comprehension* dengan dua syarat: tipe cocok dan
    # `bus_id` ada di `bus_terhubung(...)` komponen itu. Dipakai analisis untuk menghitung beban
    # atau pembangkit di tiap bus.
    def komponen_di_bus(self, bus_id, tipe):
        """Daftar node bertipe `tipe` (load / gen / grid / trafo) yang tersambung ke bus."""
        return [n for n in self.nodes.values()
                if n["tipe"] == tipe and bus_id in self.bus_terhubung(n["id"])]

    # `tambah_link(dari, ke, ...)` membuat sambungan dan memvalidasi dulu. Baris 272-273: kedua
    # komponen harus ada. Baris 274-275: tidak boleh ke dirinya sendiri. Baris 276-278: `ta`, `tb` =
    # tipe kedua ujung; salah satunya wajib `bus` (komponen hanya boleh menyambung ke bus). Baris
    # 279-281: tidak boleh ada link ganda antara dua komponen yang sama; himpunan `{a, b}`
    # dibandingkan agar arah tidak berpengaruh.
    def tambah_link(self, dari, ke, port_dari=None, port_ke=None, **params):
        if dari not in self.nodes or ke not in self.nodes:
            raise ValueError("Komponen tidak ditemukan.")
        if dari == ke:
            raise ValueError("Tidak bisa menghubungkan komponen ke dirinya sendiri.")
        ta, tb = self.nodes[dari]["tipe"], self.nodes[ke]["tipe"]
        if "bus" not in (ta, tb):
            raise ValueError("Hubungkan komponen ke sebuah bus.")
        for l in self.links.values():
            if {l["dari"], l["ke"]} == {dari, ke}:
                raise ValueError("Kedua komponen sudah terhubung.")
        # Memeriksa batas sambungan. Untuk tiap ujung, ambil batas dari `BATAS_SAMBUNGAN` (bus tidak
        # punya batas, sehingga `.get` menghasilkan `None`). Jika batas ada dan jumlah link yang
        # sudah dimiliki node itu sudah mencapai batas, dilempar `ValueError` berisi nama komponen
        # dan batasnya.
        for nid, tipe in ((dari, ta), (ke, tb)):
            batas = BATAS_SAMBUNGAN.get(tipe)
            if batas and len(self._link_node(nid)) >= batas:
                raise ValueError(
                    f"{self.nodes[nid]['label']} sudah mencapai batas sambungan ({batas})."
                )

        # Menentukan jenis link. Jika kedua ujung bus, dibuat line (saluran): nomor dari
        # `_nomor("line")`, id `line3`, label "Line 3", parameter default saluran yang bisa ditimpa
        # `params`. Selain itu dibuat sambung (`conn`): id `conn5`, label kosong, tanpa parameter.
        if ta == "bus" and tb == "bus":
            n = self._nomor("line")
            lid, tipe, label = f"line{n}", "line", f"Line {n}"
            isi = param_default("line")
            isi.update(params)
        else:
            n = self._nomor("conn")
            lid, tipe, label, isi = f"conn{n}", "sambung", "", {}
        # Menyimpan link ke kamus `links` dengan kunci `id`, `tipe`, `label`, `dari`, `ke`,
        # `params`. Jika pemanggil memberi nama port, disimpan sebagai teks pada
        # `port_dari`/`port_ke` (opsional, sesuai docstring). Mengembalikan id link.
        self.links[lid] = {
            "id": lid,
            "tipe": tipe,
            "label": label,
            "dari": dari,
            "ke": ke,
            "params": isi,
        }
        if port_dari is not None:
            self.links[lid]["port_dari"] = str(port_dari)
        if port_ke is not None:
            self.links[lid]["port_ke"] = str(port_ke)
        return lid

    # `hapus_link(lid)` menghapus satu link; `pop(..., None)` aman walau id tidak ada.
    def hapus_link(self, lid):
        self.links.pop(lid, None)

    # `_cari(id_)` mencari komponen di `nodes`, kalau tidak ada di `links`; hasil `None` bila tidak
    # ketemu (operator `or` mengembalikan nilai pertama yang "benar"). `sejenis(id_)` mengembalikan
    # id komponen lain yang bertipe sama, dipakai dialog salin untuk daftar tujuan. Bila komponen
    # tidak ada atau tidak punya parameter (mis. `sambung`), hasilnya daftar kosong.
    # ── salin parameter antar komponen sejenis ────────────────────────────
    def _cari(self, id_):
        """Komponen (node atau link) dengan id ini, atau None."""
        return self.nodes.get(id_) or self.links.get(id_)

    def sejenis(self, id_):
        """Id komponen lain bertipe sama (misalnya semua Line selain yang ini)."""
        asal = self._cari(id_)
        if asal is None or not asal["params"]:
            return []
        semua = list(self.nodes.values()) + list(self.links.values())
        return [e["id"] for e in semua if e["tipe"] == asal["tipe"] and e["id"] != id_]

    # `salin_parameter(sumber_id, target_ids, kunci)` menyalin nilai parameter dari satu komponen ke
    # beberapa komponen sejenis. Tahap validasi dulu: sumber harus ada (baris 355-356); `kunci`
    # disaring hanya yang memang ada di parameter sumber (baris 357); tiap tujuan dilewati bila sama
    # dengan sumber, dilempar error bila tidak ditemukan atau tipenya beda (baris 359-367). Karena
    # semua diperiksa sebelum ada yang diubah, jika ada satu yang salah tidak ada perubahan sama
    # sekali (atomik).
    def salin_parameter(self, sumber_id, target_ids, kunci):
        """Salin nilai parameter `kunci` dari komponen sumber ke komponen tujuan.

        Tujuan harus bertipe sama dengan sumber. Semua tujuan diperiksa dulu, jadi kalau ada
        yang salah tidak ada yang berubah. Mengembalikan jumlah komponen yang nilainya berubah.
        """
        sumber = self._cari(sumber_id)
        if sumber is None:
            raise ValueError("Komponen sumber tidak ditemukan.")
        kunci = [k for k in kunci if k in sumber["params"]]
        tujuan = []
        for tid in target_ids:
            if tid == sumber_id:
                continue
            t = self._cari(tid)
            if t is None:
                raise ValueError("Komponen tujuan tidak ditemukan.")
            if t["tipe"] != sumber["tipe"]:
                raise ValueError(f"{t['label']} tidak sejenis dengan {sumber['label']}.")
            tujuan.append(t)
        # Tahap penerapan. Untuk tiap tujuan, tiap parameter yang nilainya berbeda ditimpa dan
        # `beda` ditandai `True`. `berubah += beda` menambah 1 jika ada perubahan (`True` dihitung
        # 1). Fungsi mengembalikan berapa komponen yang benar-benar berubah; angka ini ditampilkan
        # sebagai pesan ke pengguna.
        berubah = 0
        for t in tujuan:
            beda = False
            for k in kunci:
                if t["params"].get(k) != sumber["params"][k]:
                    t["params"][k] = sumber["params"][k]
                    beda = True
            berubah += beda
        return berubah

    # `jumlah()` menghitung jumlah tiap jenis. `h` dimulai dengan semua tipe node bernilai 0,
    # ditambah kunci `line`. Lalu tiap node menambah hitungan tipenya, dan tiap link bertipe `line`
    # menambah hitungan `line` (link `sambung` tidak dihitung).
    # ── ringkasan ─────────────────────────────────────────────────────────
    def jumlah(self):
        """Jumlah tiap jenis komponen: bus, grid, load, gen, trafo, line."""
        h = {t: 0 for t in TIPE_NODE}
        h["line"] = 0
        for n in self.nodes.values():
            h[n["tipe"]] += 1
        for l in self.links.values():
            if l["tipe"] == "line":
                h["line"] += 1
        return h

    # `ringkas_teks()` membuat teks ringkas seperti "3 bus, 2 line, 2 beban, 1 PV". `urut`
    # menetapkan urutan tampil dan nama Indonesianya. Komprehensi hanya menyertakan jenis yang
    # jumlahnya bukan nol (`if j[k]`), lalu digabung dengan koma. Kosong bila proyek kosong.
    def ringkas_teks(self):
        """Contoh: '3 bus, 2 line, 2 beban, 1 PV'. Kosong jika belum ada komponen."""
        j = self.jumlah()
        urut = [("bus", "bus"), ("line", "line"), ("trafo", "trafo"),
                ("load", "beban"), ("gen", "PV"), ("grid", "grid")]
        return ", ".join(f"{j[k]} {nama}" for k, nama in urut if j[k])

    # `to_dict()` mengubah proyek menjadi kamus yang siap disimpan JSON: versi, nodes, links, dan
    # penghitung. Dipakai oleh simpan, riwayat (undo/redo), dan pengecekan "belum tersimpan".
    # ── simpan / buka ─────────────────────────────────────────────────────
    def to_dict(self):
        return {
            "versi": VERSI,
            "nodes": self.nodes,
            "links": self.links,
            "hitung": self._hitung,
        }

    # `isi_dari(data)` memuat proyek dari kamus. Data dimigrasi dulu (`_migrasi`), isi lama
    # dikosongkan, lalu `nodes`, `links`, dan `_hitung` diisi dari data. Memakai `dict(...)` agar
    # yang disimpan adalah salinan dangkal kamusnya.
    def isi_dari(self, data):
        data = _migrasi(data)
        self.kosongkan()
        self.nodes = dict(data["nodes"])
        self.links = dict(data["links"])
        self._hitung = dict(data.get("hitung", {}))

    # `simpan(path)` menulis `to_dict()` ke berkas JSON: `indent=2` agar rapi dibaca manusia,
    # `ensure_ascii=False` agar huruf non-ASCII tidak diubah jadi kode escape. `buka(path)` membaca
    # berkas JSON dan meneruskannya ke `isi_dari`. `with open(...)` menutup berkas otomatis setelah
    # selesai.
    def simpan(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    def buka(self, path):
        with open(path, "r", encoding="utf-8") as f:
            self.isi_dari(json.load(f))
