"""
Aplikasi Desktop Klinik (Tkinter + SQLite) - gaya Windows Forms ala VB.NET
  Form utama  : FormUtama  (header berwarna + TabControl + StatusStrip)
  Tab         : PanelBeranda (dashboard), PanelPasien, PanelDokter,
                PanelJanji, PanelRekam (turunan PanelData)
  Kontrol     : Label, TextBox (Entry), ComboBox, Button, DataGridView (Treeview),
                DateTimePicker (PilihTanggal)
Fitur: dashboard, CRUD, ubah data (klik ganda baris), kalender, filter status,
       urut kolom (klik judul), rekam medis, riwayat pasien, ekspor CSV.
Logika bisnis ada di klinik_core.py.
Jalankan: python klinik_desktop.py
"""
import calendar
import csv
import re
import tkinter as tk
from datetime import date
from tkinter import filedialog, font as tkfont, messagebox, ttk

from klinik_core import (DB_PATH, Database, Dokter, Janji, Klinik, KlinikError,
                         Pasien, RekamMedis)


# ======================================================================
# TEMA WARNA
# ======================================================================
class Tema:
    UTAMA, UTAMA_GELAP, UTAMA_MUDA = "#0f766e", "#115e59", "#ccfbf1"
    LATAR, KARTU, TEKS, TEKS_REDUP = "#eef4f3", "#ffffff", "#1f2937", "#6b7280"
    BAHAYA, NETRAL, INFO = "#b91c1c", "#64748b", "#0369a1"
    STATUS = {"Menunggu": "#fef3c7", "Selesai": "#d1fae5", "Batal": "#fee2e2"}
    ZEBRA = "#f1f8f7"


def rupiah(n: int) -> str:
    return "Rp " + f"{int(n):,}".replace(",", ".")


def terapkan_tema(root: tk.Tk):
    tkfont.nametofont("TkDefaultFont").configure(size=10)
    tkfont.nametofont("TkTextFont").configure(size=10)
    root.configure(bg=Tema.LATAR)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=Tema.LATAR, foreground=Tema.TEKS)
    s.configure("TLabelframe", background=Tema.LATAR, bordercolor=Tema.UTAMA_MUDA)
    s.configure("TLabelframe.Label", background=Tema.LATAR, foreground=Tema.UTAMA,
                font=("TkDefaultFont", 10, "bold"))
    s.configure("TNotebook", background=Tema.LATAR, borderwidth=0)
    s.configure("TNotebook.Tab", padding=(18, 7), background="#cfe3e0", foreground=Tema.TEKS)
    s.map("TNotebook.Tab", background=[("selected", Tema.UTAMA)],
          foreground=[("selected", "white")])
    for nama, warna, aktif in (("TButton", Tema.UTAMA, Tema.UTAMA_GELAP),
                               ("Bahaya.TButton", Tema.BAHAYA, "#991b1b"),
                               ("Netral.TButton", Tema.NETRAL, "#475569"),
                               ("Info.TButton", Tema.INFO, "#075985")):
        s.configure(nama, background=warna, foreground="white", padding=(12, 5),
                    borderwidth=0, focusthickness=0)
        s.map(nama, background=[("active", aktif), ("disabled", "#cbd5e1")])
    s.configure("TEntry", fieldbackground="white", padding=3)
    s.configure("TCombobox", fieldbackground="white", padding=3)
    s.map("TCombobox", fieldbackground=[("readonly", "white")])
    s.configure("Treeview", rowheight=27, background="white", fieldbackground="white",
                foreground=Tema.TEKS, bordercolor=Tema.UTAMA_MUDA)
    s.configure("Treeview.Heading", background=Tema.UTAMA, foreground="white",
                font=("TkDefaultFont", 10, "bold"), padding=5, relief="flat")
    s.map("Treeview.Heading", background=[("active", Tema.UTAMA_GELAP)])
    s.map("Treeview", background=[("selected", "#0d9488")], foreground=[("selected", "white")])
    # perbaikan bug warna baris (tag) pada Tk 8.6.9
    for opsi in ("foreground", "background"):
        peta = [e for e in s.map("Treeview", query_opt=opsi) if e[:2] != ("!disabled", "!selected")]
        s.map("Treeview", **{opsi: peta})


def beri_warna_baris(grid: ttk.Treeview):
    for status, warna in Tema.STATUS.items():
        grid.tag_configure(status, background=warna)
    grid.tag_configure("genap", background="white")
    grid.tag_configure("ganjil", background=Tema.ZEBRA)


def sesuaikan_kolom(grid: ttk.Treeview, baris, minimal: int = 50, maksimal: int = 380):
    """Lebar tiap kolom mengikuti isi terpanjang; kolom terakhir mengisi sisa ruang."""
    biasa = tkfont.nametofont("TkDefaultFont")
    tebal = biasa.copy()
    tebal.configure(weight="bold")
    kolom = grid["columns"]
    for i, k in enumerate(kolom):
        lebar = tebal.measure(k) + 30                       # ruang untuk judul kolom
        for nilai in baris:
            lebar = max(lebar, biasa.measure(str(nilai[i])) + 22)
        grid.column(k, width=max(minimal, min(maksimal, lebar)), minwidth=minimal,
                    stretch=(i == len(kolom) - 1))


# ======================================================================
# KONTROL KALENDER (seperti DateTimePicker di VB.NET)
# ======================================================================
class PilihTanggal(ttk.Frame):
    """Kotak tanggal + tombol yang membuka kalender. Nilai berupa teks YYYY-MM-DD."""

    BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
             "Agustus", "September", "Oktober", "November", "Desember")
    HARI = ("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min")

    def __init__(self, master, min_tgl=None, max_tgl=None, tahun_awal=None):
        super().__init__(master)
        self.min_tgl, self.max_tgl = min_tgl, max_tgl
        self.tahun_awal = tahun_awal or date.today().year
        self._var = tk.StringVar()
        self._popup = None
        self.entry = ttk.Entry(self, textvariable=self._var, state="readonly")
        self.entry.pack(side="left", fill="x", expand=True)
        ttk.Button(self, text="Kalender", width=9, command=self.buka,
                   style="Info.TButton").pack(side="left", padx=(4, 0))
        self.entry.bind("<Button-1>", lambda e: self.buka())

    def get(self) -> str:
        return self._var.get()

    def set(self, teks: str):
        self._var.set(teks)

    def _tanggal_terpilih(self):
        try:
            return date.fromisoformat(self._var.get())
        except ValueError:
            return None

    def buka(self):
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.destroy()
            self._popup = None
            return
        awal = self._tanggal_terpilih() or date(self.tahun_awal, 1, 1)
        self._tahun, self._bulan = awal.year, awal.month

        p = self._popup = tk.Toplevel(self, bg=Tema.LATAR)
        p.title("Pilih Tanggal")
        p.resizable(False, False)
        p.transient(self.winfo_toplevel())
        p.geometry(f"+{self.winfo_rootx()}+{self.winfo_rooty() + self.winfo_height()}")

        atas = ttk.Frame(p, padding=6)
        atas.pack(fill="x")
        ttk.Button(atas, text="<", width=3, command=lambda: self._geser(-1)).pack(side="left")
        self.cboBulan = ttk.Combobox(atas, values=self.BULAN, state="readonly", width=10)
        self.cboBulan.pack(side="left", padx=4)
        y1 = self.min_tgl.year if self.min_tgl else 1900
        y2 = self.max_tgl.year if self.max_tgl else date.today().year + 10
        self.cboTahun = ttk.Combobox(atas, values=list(range(y2, y1 - 1, -1)),
                                     state="readonly", width=6)
        self.cboTahun.pack(side="left")
        ttk.Button(atas, text=">", width=3, command=lambda: self._geser(1)).pack(side="left", padx=(4, 0))
        self.cboBulan.bind("<<ComboboxSelected>>", self._ganti_bulan_tahun)
        self.cboTahun.bind("<<ComboboxSelected>>", self._ganti_bulan_tahun)

        self.bingkaiHari = ttk.Frame(p, padding=(6, 0, 6, 6))
        self.bingkaiHari.pack()
        self._gambar()

    def _geser(self, arah: int):
        bulan = self._bulan - 1 + arah
        self._tahun += bulan // 12
        self._bulan = bulan % 12 + 1
        self._gambar()

    def _ganti_bulan_tahun(self, _e=None):
        self._bulan = self.cboBulan.current() + 1
        self._tahun = int(self.cboTahun.get())
        self._gambar()

    def _gambar(self):
        self.cboBulan.current(self._bulan - 1)
        self.cboTahun.set(self._tahun)
        for w in self.bingkaiHari.winfo_children():
            w.destroy()
        for kol, nama in enumerate(self.HARI):
            ttk.Label(self.bingkaiHari, text=nama, width=4, anchor="center",
                      foreground=Tema.UTAMA).grid(row=0, column=kol)
        terpilih = self._tanggal_terpilih()
        for baris, minggu in enumerate(calendar.Calendar(0).monthdayscalendar(self._tahun, self._bulan), 1):
            for kol, hari in enumerate(minggu):
                if hari == 0:
                    continue
                tgl = date(self._tahun, self._bulan, hari)
                boleh = not ((self.min_tgl and tgl < self.min_tgl) or (self.max_tgl and tgl > self.max_tgl))
                tb = tk.Button(self.bingkaiHari, text=str(hari), width=3, relief="flat",
                               bg="white", state="normal" if boleh else "disabled",
                               command=lambda t=tgl: self._pilih(t))
                if tgl == terpilih:
                    tb.configure(bg=Tema.UTAMA, fg="white")
                elif tgl == date.today():
                    tb.configure(bg=Tema.UTAMA_MUDA)
                tb.grid(row=baris, column=kol, padx=1, pady=1)

    def _pilih(self, tgl: date):
        self._var.set(tgl.isoformat())
        self._popup.destroy()
        self._popup = None


# ======================================================================
# KARTU STATISTIK (dashboard)
# ======================================================================
class KartuStat(tk.Frame):
    def __init__(self, master, judul: str, warna: str):
        super().__init__(master, bg=Tema.KARTU, highlightthickness=1,
                         highlightbackground="#d5e3e1")
        tk.Frame(self, bg=warna, width=7).pack(side="left", fill="y")
        isi = tk.Frame(self, bg=Tema.KARTU)
        isi.pack(side="left", fill="both", expand=True, padx=12, pady=10)
        tk.Label(isi, text=judul, bg=Tema.KARTU, fg=Tema.TEKS_REDUP, anchor="w").pack(fill="x")
        self.lblNilai = tk.Label(isi, text="0", bg=Tema.KARTU, fg=warna, anchor="w",
                                 font=("TkDefaultFont", 20, "bold"))
        self.lblNilai.pack(fill="x")

    def set(self, nilai):
        self.lblNilai.configure(text=str(nilai))


# ======================================================================
# KELAS DASAR UNTUK SEMUA TAB (seperti UserControl di VB.NET)
# ======================================================================
class PanelData(ttk.Frame):
    """Tab: kotak input di atas, tombol di tengah, tabel di bawah."""

    KOLOM: tuple = ()               # ((judul, lebar), ...)
    NAMA_BERKAS = "data.csv"

    def __init__(self, master, klinik: Klinik, setelah_ubah=lambda: None):
        super().__init__(master, padding=10)
        self.klinik = klinik
        self.setelah_ubah = setelah_ubah
        self._id_edit = None
        self._data = {}             # iid -> nilai kolom (untuk ekspor CSV)
        self._urut = {}

        self.grpInput = ttk.LabelFrame(self, text="Input Data", padding=10)
        self.grpInput.pack(fill="x")
        self.grpInput.columnconfigure((1, 3), weight=1)
        self.buat_input(self.grpInput)

        self.lblMode = ttk.Label(self, text="", foreground=Tema.INFO)
        self.lblMode.pack(fill="x", pady=(6, 0))

        self.barTombol = ttk.Frame(self)
        self.barTombol.pack(fill="x", pady=6)
        self.btnSimpan = ttk.Button(self.barTombol, text="Simpan", command=self.on_simpan)
        self.btnSimpan.pack(side="left")
        ttk.Button(self.barTombol, text="Hapus", style="Bahaya.TButton",
                   command=self.on_hapus).pack(side="left", padx=6)
        ttk.Button(self.barTombol, text="Bersihkan", style="Netral.TButton",
                   command=self.bersihkan).pack(side="left")
        ttk.Button(self.barTombol, text="Ekspor CSV", style="Info.TButton",
                   command=self.on_ekspor).pack(side="right", padx=(6, 0))
        self.tambah_tombol(self.barTombol)

        self.lblRingkas = ttk.Label(self, text="", foreground=Tema.TEKS_REDUP)
        self.lblRingkas.pack(side="bottom", fill="x", pady=(6, 0))

        kotak = ttk.Frame(self)
        kotak.pack(fill="both", expand=True)
        self.grid = ttk.Treeview(kotak, columns=[k[0] for k in self.KOLOM],
                                 show="headings", selectmode="browse")
        for judul, lebar in self.KOLOM:
            self.grid.heading(judul, anchor="w", text=judul, command=lambda j=judul: self.urutkan(j))
            self.grid.column(judul, width=lebar, anchor="w")
        beri_warna_baris(self.grid)
        scroll = ttk.Scrollbar(kotak, orient="vertical", command=self.grid.yview)
        self.grid.configure(yscrollcommand=scroll.set)
        self.grid.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.grid.bind("<<TreeviewSelect>>", lambda e: self.on_pilih_baris())
        self.grid.bind("<Double-1>", lambda e: self.on_klik_ganda())


    # ---- hook untuk kelas turunan -------------------------------------
    def buat_input(self, induk): ...
    def tambah_tombol(self, bar): ...
    def simpan(self): ...
    def ubah(self, id_: int): ...
    def muat_ke_form(self, id_: int): ...
    def kosongkan_form(self): ...
    def ambil_baris(self) -> list: return []     # [(id, (nilai kolom...)), ...]
    def hapus_id(self, id_: int): ...
    def on_pilih_baris(self): ...
    def saat_dibuka(self): self.muat()
    def pesan_hapus(self) -> str: return "Hapus data terpilih?"
    def tag_baris(self, nilai): return None
    def teks_ringkas(self, jumlah: int) -> str: return f"{jumlah} data"

    # ---- bantuan ------------------------------------------------------
    @staticmethod
    def tambah_field(induk, label, baris, kolom, widget):
        ttk.Label(induk, text=label).grid(row=baris, column=kolom * 2, sticky="w", padx=(0, 6), pady=3)
        widget.grid(row=baris, column=kolom * 2 + 1, sticky="ew", padx=(0, 16), pady=3)
        return widget

    def id_terpilih(self):
        pilihan = self.grid.selection()
        return int(pilihan[0]) if pilihan else None

    def muat(self):
        self.grid.delete(*self.grid.get_children())
        self._data = {}
        baris = self.ambil_baris()
        for i, (id_, nilai) in enumerate(baris):
            tag = self.tag_baris(nilai) or ("genap" if i % 2 == 0 else "ganjil")
            self.grid.insert("", "end", iid=str(id_), values=nilai, tags=(tag,))
            self._data[str(id_)] = nilai
        sesuaikan_kolom(self.grid, self._data.values())
        self.lblRingkas.configure(text=self.teks_ringkas(len(baris)))
        self.setelah_ubah()

    def urutkan(self, judul: str):
        naik = not self._urut.get(judul, False)
        self._urut = {judul: naik}

        def kunci(iid):
            teks = str(self.grid.set(iid, judul))
            angka = re.sub(r"[^\d]", "", teks)
            if re.fullmatch(r"(Rp )?[\d.]+", teks) and angka:
                return (0, int(angka), "")
            return (1, 0, teks.lower())

        for pos, iid in enumerate(sorted(self.grid.get_children(""), key=kunci, reverse=not naik)):
            self.grid.move(iid, "", pos)
            tag = self.grid.item(iid, "tags")
            if tag and tag[0] in ("genap", "ganjil"):
                self.grid.item(iid, tags=("genap" if pos % 2 == 0 else "ganjil",))

    def _aman(self, fungsi):
        try:
            fungsi()
        except KlinikError as e:
            messagebox.showwarning("Perhatian", str(e), parent=self)
        except ValueError:
            messagebox.showwarning("Perhatian", "Data tidak valid.", parent=self)

    def _mode_edit(self, id_):
        self._id_edit = id_
        self.btnSimpan.configure(text="Simpan Perubahan" if id_ else "Simpan")
        self.lblMode.configure(text=f"Mode ubah data (ID {id_}). Klik Bersihkan untuk batal." if id_ else "")

    # ---- event handler (seperti btnSimpan_Click) ----------------------
    def bersihkan(self):
        self._mode_edit(None)
        self.kosongkan_form()

    def on_simpan(self):
        def kerja():
            if self._id_edit is None:
                self.simpan()
                pesan = "Data berhasil disimpan."
            else:
                self.ubah(self._id_edit)
                pesan = "Perubahan berhasil disimpan."
            self.bersihkan()
            self.muat()
            messagebox.showinfo("Berhasil", pesan, parent=self)
        self._aman(kerja)

    def on_klik_ganda(self):
        id_ = self.id_terpilih()
        if id_ is None:
            return

        def kerja():
            self.muat_ke_form(id_)
        self._aman(kerja)

    def on_hapus(self):
        id_ = self.id_terpilih()
        if id_ is None:
            messagebox.showinfo("Info", "Pilih baris di tabel terlebih dahulu.", parent=self)
            return
        if messagebox.askyesno("Konfirmasi", self.pesan_hapus(), parent=self):
            self.hapus_id(id_)
            if self._id_edit == id_:
                self.bersihkan()
            self.muat()

    def on_ekspor(self):
        if not self._data:
            messagebox.showinfo("Info", "Tidak ada data untuk diekspor.", parent=self)
            return
        nama = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", initialfile=self.NAMA_BERKAS,
            filetypes=[("File CSV (Excel)", "*.csv")])
        if not nama:
            return
        with open(nama, "w", newline="", encoding="utf-8-sig") as f:
            tulis = csv.writer(f)
            tulis.writerow([k[0] for k in self.KOLOM])
            for iid in self.grid.get_children(""):
                tulis.writerow(self._data[iid])
        messagebox.showinfo("Berhasil", f"{len(self._data)} baris diekspor ke:\n{nama}", parent=self)


# ======================================================================
# TAB BERANDA (dashboard)
# ======================================================================
class PanelBeranda(ttk.Frame):
    def __init__(self, master, klinik: Klinik):
        super().__init__(master, padding=12)
        self.klinik = klinik
        baris = ttk.Frame(self)
        baris.pack(fill="x")
        self.kartu = {}
        for kunci, judul, warna in (
                ("pasien", "Total Pasien", Tema.UTAMA),
                ("dokter", "Total Dokter", Tema.INFO),
                ("janji_hari_ini", "Janji Hari Ini", "#7c3aed"),
                ("menunggu", "Janji Menunggu", "#d97706"),
                ("pendapatan_bulan_ini", "Pendapatan Bulan Ini", "#15803d")):
            k = KartuStat(baris, judul, warna)
            k.pack(side="left", fill="x", expand=True, padx=4)
            self.kartu[kunci] = k

        kotak = ttk.LabelFrame(self, text="Jadwal Hari Ini", padding=8)
        kotak.pack(fill="both", expand=True, pady=(14, 0))
        kolom = ("Jam", "Pasien", "Dokter", "Keluhan", "Status")
        self.grid = ttk.Treeview(kotak, columns=kolom, show="headings", selectmode="none")
        for judul, lebar in zip(kolom, (70, 180, 200, 240, 90)):
            self.grid.heading(judul, anchor="w", text=judul)
            self.grid.column(judul, width=lebar, anchor="w")
        beri_warna_baris(self.grid)
        self.grid.pack(fill="both", expand=True)
        self.lblKosong = ttk.Label(kotak, text="", foreground=Tema.TEKS_REDUP)
        self.lblKosong.pack(fill="x", pady=(6, 0))

    def muat(self):
        r = self.klinik.ringkasan()
        for kunci, kartu in self.kartu.items():
            kartu.set(rupiah(r[kunci]) if kunci == "pendapatan_bulan_ini" else r[kunci])
        self.grid.delete(*self.grid.get_children())
        janji = self.klinik.janji.pada_tanggal(date.today())
        for j in janji:
            self.grid.insert("", "end", values=(j.jam, j.nama_pasien, j.nama_dokter,
                                                j.keluhan, j.status), tags=(j.status,))
        sesuaikan_kolom(self.grid, [self.grid.item(i, 'values') for i in self.grid.get_children()])
        self.lblKosong.configure(text="" if janji else "Belum ada janji untuk hari ini.")

    def saat_dibuka(self):
        self.muat()


# ======================================================================
# TAB PASIEN
# ======================================================================
class PanelPasien(PanelData):
    KOLOM = (("Nama", 180), ("Tgl Lahir", 90), ("Umur", 50),
             ("JK", 80), ("Telepon", 110), ("Alamat", 220))
    NAMA_BERKAS = "data_pasien.csv"

    def buat_input(self, induk):
        self.txtNama = self.tambah_field(induk, "Nama", 0, 0, ttk.Entry(induk))
        self.txtLahir = self.tambah_field(induk, "Tgl Lahir", 0, 1, PilihTanggal(
            induk, max_tgl=date.today(), tahun_awal=2000))
        self.cboJK = self.tambah_field(induk, "Jenis Kelamin", 1, 0, ttk.Combobox(
            induk, values=Pasien.JENIS_KELAMIN, state="readonly"))
        self.txtTelepon = self.tambah_field(induk, "Telepon", 1, 1, ttk.Entry(induk))
        self.txtAlamat = self.tambah_field(induk, "Alamat", 2, 0, ttk.Entry(induk))
        self.cboJK.current(0)

    def tambah_tombol(self, bar):
        self.txtCari = ttk.Entry(bar, width=22)
        self.txtCari.pack(side="right")
        ttk.Label(bar, text="Cari nama:").pack(side="right", padx=6)
        self.txtCari.bind("<KeyRelease>", lambda e: self.muat())
        ttk.Button(bar, text="Riwayat Kunjungan", style="Info.TButton",
                   command=self.on_riwayat).pack(side="right", padx=(0, 12))

    def _baca_form(self, id_=None) -> Pasien:
        return Pasien(self.txtNama.get(), self.txtLahir.get(), self.cboJK.get(),
                      self.txtTelepon.get(), self.txtAlamat.get(), id_)

    def simpan(self):
        self.klinik.daftarkan_pasien(self._baca_form())

    def ubah(self, id_):
        self.klinik.perbarui_pasien(self._baca_form(id_))

    def muat_ke_form(self, id_):
        p = self.klinik.pasien.cari_id(id_)
        if p is None:
            return
        self.kosongkan_form()
        self.txtNama.insert(0, p.nama)
        self.txtLahir.set(p.tanggal_lahir.isoformat())
        self.cboJK.set(p.jenis_kelamin)
        self.txtTelepon.insert(0, p.telepon)
        self.txtAlamat.insert(0, p.alamat)
        self._mode_edit(id_)

    def kosongkan_form(self):
        for t in (self.txtNama, self.txtTelepon, self.txtAlamat):
            t.delete(0, "end")
        self.txtLahir.set("")
        self.cboJK.current(0)
        self.txtNama.focus_set()

    def ambil_baris(self):
        kata = self.txtCari.get().strip() if hasattr(self, "txtCari") else ""
        return [(p.id, (p.nama, p.tanggal_lahir, p.umur, p.jenis_kelamin, p.telepon, p.alamat))
                for p in self.klinik.pasien.cari(kata)]

    def hapus_id(self, id_):
        self.klinik.pasien.hapus(id_)

    def pesan_hapus(self):
        return "Hapus pasien beserta semua janji dan rekam mediknya?"

    def teks_ringkas(self, jumlah):
        return f"{jumlah} pasien   |   Klik ganda baris untuk mengubah data"

    def on_riwayat(self):
        id_ = self.id_terpilih()
        if id_ is None:
            messagebox.showinfo("Info", "Pilih pasien di tabel terlebih dahulu.", parent=self)
            return
        p = self.klinik.pasien.cari_id(id_)
        JendelaRiwayat(self, p, self.klinik.rekam.riwayat_pasien(id_))


class JendelaRiwayat(tk.Toplevel):
    """Jendela daftar kunjungan & rekam medis seorang pasien."""

    def __init__(self, master, pasien: Pasien, baris: list):
        super().__init__(master, bg=Tema.LATAR)
        self.title(f"Riwayat Kunjungan - {pasien.nama}")
        self.geometry("1000x360")
        self.transient(master.winfo_toplevel())
        ttk.Label(self, text=pasien.deskripsi(), font=("TkDefaultFont", 11, "bold"),
                  foreground=Tema.UTAMA, padding=10).pack(fill="x")
        kolom = ("Tanggal", "Dokter", "Keluhan", "Status", "Diagnosa", "Tindakan", "Resep", "Biaya")
        g = ttk.Treeview(self, columns=kolom, show="headings", selectmode="none")
        for judul, lebar in zip(kolom, (90, 160, 140, 80, 130, 130, 140, 90)):
            g.heading(judul, anchor="w", text=judul)
            g.column(judul, width=lebar, anchor="w")
        beri_warna_baris(g)
        data = [(t, dokter, keluhan, status, diag or "-", tind or "-", resep or "-",
                 rupiah(biaya) if biaya is not None else "-")
                for t, dokter, keluhan, status, diag, tind, resep, biaya in baris]
        for nilai in data:
            g.insert("", "end", tags=(nilai[3],), values=nilai)
        sesuaikan_kolom(g, data)
        g.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        if not baris:
            ttk.Label(self, text="Belum ada kunjungan.", padding=6).pack()


# ======================================================================
# TAB DOKTER
# ======================================================================
class PanelDokter(PanelData):
    KOLOM = (("Nama", 200), ("Spesialis", 140), ("Jadwal Praktik", 260))
    NAMA_BERKAS = "data_dokter.csv"

    def buat_input(self, induk):
        self.txtNama = self.tambah_field(induk, "Nama", 0, 0, ttk.Entry(induk))
        self.txtSpesialis = self.tambah_field(induk, "Spesialis", 0, 1, ttk.Entry(induk))
        self.txtJadwal = self.tambah_field(induk, "Jadwal Praktik", 1, 0, ttk.Entry(induk))

    def _baca_form(self, id_=None) -> Dokter:
        return Dokter(self.txtNama.get(), self.txtSpesialis.get(), self.txtJadwal.get(), id_)

    def simpan(self):
        self.klinik.tambah_dokter(self._baca_form())

    def ubah(self, id_):
        self.klinik.perbarui_dokter(self._baca_form(id_))

    def muat_ke_form(self, id_):
        d = self.klinik.dokter.cari_id(id_)
        if d is None:
            return
        self.kosongkan_form()
        self.txtNama.insert(0, d.nama)
        self.txtSpesialis.insert(0, d.spesialis)
        self.txtJadwal.insert(0, d.jadwal)
        self._mode_edit(id_)

    def kosongkan_form(self):
        for t in (self.txtNama, self.txtSpesialis, self.txtJadwal):
            t.delete(0, "end")
        self.txtNama.focus_set()

    def ambil_baris(self):
        return [(d.id, (d.nama, d.spesialis, d.jadwal)) for d in self.klinik.dokter.semua()]

    def hapus_id(self, id_):
        self.klinik.dokter.hapus(id_)

    def pesan_hapus(self):
        return "Hapus dokter beserta semua janjinya?"

    def teks_ringkas(self, jumlah):
        return f"{jumlah} dokter   |   Klik ganda baris untuk mengubah data"


# ======================================================================
# TAB JANJI TEMU
# ======================================================================
class PanelJanji(PanelData):
    KOLOM = (("Tanggal", 90), ("Jam", 60), ("Pasien", 170),
             ("Dokter", 170), ("Keluhan", 200), ("Status", 80))
    NAMA_BERKAS = "data_janji.csv"

    def buat_input(self, induk):
        self._id_pasien, self._id_dokter = {}, {}
        self.cboPasien = self.tambah_field(induk, "Pasien", 0, 0, ttk.Combobox(induk, state="readonly"))
        self.cboDokter = self.tambah_field(induk, "Dokter", 0, 1, ttk.Combobox(induk, state="readonly"))
        self.txtTanggal = self.tambah_field(induk, "Tanggal", 1, 0, PilihTanggal(
            induk, min_tgl=date.today()))
        self.txtJam = self.tambah_field(induk, "Jam (HH:MM)", 1, 1, ttk.Entry(induk))
        self.txtKeluhan = self.tambah_field(induk, "Keluhan", 2, 0, ttk.Entry(induk))
        self.kosongkan_form()

    def tambah_tombol(self, bar):
        ttk.Button(bar, text="Ubah Status", command=self.on_ubah_status).pack(side="right")
        self.cboStatus = ttk.Combobox(bar, values=Janji.DAFTAR_STATUS, state="readonly", width=10)
        self.cboStatus.current(0)
        self.cboStatus.pack(side="right", padx=6)
        ttk.Label(bar, text="  ").pack(side="right")
        self.cboFilter = ttk.Combobox(bar, values=("Semua",) + Janji.DAFTAR_STATUS,
                                      state="readonly", width=10)
        self.cboFilter.current(0)
        self.cboFilter.pack(side="right")
        ttk.Label(bar, text="Filter:").pack(side="right", padx=6)
        self.cboFilter.bind("<<ComboboxSelected>>", lambda e: self.muat())

    def segarkan_pilihan(self):
        """Isi ulang ComboBox pasien & dokter (dipanggil saat tab dibuka)."""
        self._id_pasien = {f"{p.nama} (#{p.id})": p.id for p in self.klinik.pasien.semua()}
        self._id_dokter = {f"{d.nama} - {d.spesialis} (#{d.id})": d.id for d in self.klinik.dokter.semua()}
        self.cboPasien.configure(values=list(self._id_pasien))
        self.cboDokter.configure(values=list(self._id_dokter))
        if self._id_pasien and self.cboPasien.get() not in self._id_pasien:
            self.cboPasien.current(0)
        if self._id_dokter and self.cboDokter.get() not in self._id_dokter:
            self.cboDokter.current(0)

    def saat_dibuka(self):
        self.segarkan_pilihan()
        self.muat()

    def simpan(self):
        if self.cboPasien.get() not in self._id_pasien or self.cboDokter.get() not in self._id_dokter:
            raise KlinikError("Pilih pasien dan dokter terlebih dahulu.")
        self.klinik.buat_janji(Janji(
            self._id_pasien[self.cboPasien.get()], self._id_dokter[self.cboDokter.get()],
            self.txtTanggal.get(), self.txtJam.get().strip(), self.txtKeluhan.get()))

    def kosongkan_form(self):
        self.txtTanggal.set(date.today().isoformat())
        self.txtJam.delete(0, "end")
        self.txtKeluhan.delete(0, "end")

    def ambil_baris(self):
        filter_ = self.cboFilter.get() if hasattr(self, "cboFilter") else "Semua"
        return [(j.id, (j.tanggal, j.jam, j.nama_pasien, j.nama_dokter, j.keluhan, j.status))
                for j in self.klinik.janji.semua() if filter_ in ("Semua", j.status)]

    def tag_baris(self, nilai):
        return nilai[-1]

    def hapus_id(self, id_):
        self.klinik.janji.hapus(id_)

    def pesan_hapus(self):
        return "Hapus janji temu ini?"

    def teks_ringkas(self, jumlah):
        hitung = {s: 0 for s in Janji.DAFTAR_STATUS}
        for nilai in self._data.values():
            hitung[nilai[-1]] += 1
        return (f"{jumlah} janji   |   Menunggu: {hitung['Menunggu']}   "
                f"Selesai: {hitung['Selesai']}   Batal: {hitung['Batal']}")

    def on_pilih_baris(self):
        id_ = self.id_terpilih()
        if id_ is not None:
            self.cboStatus.set(self.grid.set(str(id_), "Status"))

    def on_ubah_status(self):
        id_ = self.id_terpilih()
        if id_ is None:
            messagebox.showinfo("Info", "Pilih janji di tabel terlebih dahulu.", parent=self)
            return
        self._aman(lambda: (self.klinik.ubah_status_janji(id_, self.cboStatus.get()), self.muat()))


# ======================================================================
# TAB REKAM MEDIS
# ======================================================================
class PanelRekam(PanelData):
    KOLOM = (("Tanggal", 90), ("Pasien", 150), ("Dokter", 150), ("Diagnosa", 150),
             ("Tindakan", 140), ("Resep", 150), ("Biaya", 90))
    NAMA_BERKAS = "rekam_medis.csv"

    def buat_input(self, induk):
        self._id_janji = {}
        self.cboJanji = self.tambah_field(induk, "Janji", 0, 0, ttk.Combobox(induk, state="readonly"))
        self.txtDiagnosa = self.tambah_field(induk, "Diagnosa", 0, 1, ttk.Entry(induk))
        self.txtTindakan = self.tambah_field(induk, "Tindakan", 1, 0, ttk.Entry(induk))
        self.txtResep = self.tambah_field(induk, "Resep Obat", 1, 1, ttk.Entry(induk))
        self.txtBiaya = self.tambah_field(induk, "Biaya (Rp)", 2, 0, ttk.Entry(induk))

    def segarkan_pilihan(self):
        """Hanya janji yang belum dibatalkan dan belum punya rekam medis."""
        self._id_janji = {
            f"{j.tanggal} {j.jam} | {j.nama_pasien} - {j.nama_dokter} (#{j.id})": j.id
            for j in self.klinik.janji.belum_direkam()}
        self.cboJanji.configure(values=list(self._id_janji))
        if self.cboJanji.get() not in self._id_janji:
            self.cboJanji.set("")

    def muat(self):
        super().muat()
        self.segarkan_pilihan()

    def simpan(self):
        if self.cboJanji.get() not in self._id_janji:
            raise KlinikError("Pilih janji temu terlebih dahulu.")
        self.klinik.simpan_rekam(RekamMedis(
            self._id_janji[self.cboJanji.get()], self.txtDiagnosa.get(),
            self.txtTindakan.get(), self.txtResep.get(), self.txtBiaya.get()))

    def kosongkan_form(self):
        self.cboJanji.set("")
        for t in (self.txtDiagnosa, self.txtTindakan, self.txtResep, self.txtBiaya):
            t.delete(0, "end")

    def ambil_baris(self):
        return [(r.id, (r.tanggal, r.nama_pasien, r.nama_dokter, r.diagnosa,
                        r.tindakan, r.resep, rupiah(r.biaya)))
                for r in self.klinik.rekam.semua()]

    def hapus_id(self, id_):
        self.klinik.rekam.hapus(id_)

    def pesan_hapus(self):
        return "Hapus rekam medis ini? (Status janji tetap Selesai)"

    def teks_ringkas(self, jumlah):
        return (f"{jumlah} rekam medis   |   Total pendapatan: "
                f"{rupiah(self.klinik.rekam.total_biaya())}   |   "
                f"Menyimpan rekam medis otomatis menandai janji Selesai")


# ======================================================================
# FORM UTAMA
# ======================================================================
class FormUtama(tk.Tk):
    def __init__(self, klinik: Klinik):
        super().__init__()
        self.title("Klinik Sehat - Sistem Informasi Klinik")
        self.geometry("1020x680")
        self.minsize(900, 580)
        self.klinik = klinik
        terapkan_tema(self)

        header = tk.Frame(self, bg=Tema.UTAMA)
        header.pack(fill="x")
        tk.Label(header, text="+  Klinik Sehat", bg=Tema.UTAMA, fg="white",
                 font=("TkDefaultFont", 18, "bold")).pack(side="left", padx=16, pady=10)
        tk.Label(header, text="Sistem Informasi Klinik", bg=Tema.UTAMA, fg=Tema.UTAMA_MUDA
                 ).pack(side="left", pady=10)
        self.lblTanggal = tk.Label(header, bg=Tema.UTAMA, fg="white")
        self.lblTanggal.pack(side="right", padx=16)

        self.lblStatus = tk.Label(self, bg=Tema.UTAMA_GELAP, fg="white", anchor="w", padx=12, pady=5)
        self.lblStatus.pack(side="bottom", fill="x")

        self.tabs = ttk.Notebook(self)               # TabControl
        self.tabs.pack(fill="both", expand=True, padx=8, pady=8)

        self.tabBeranda = PanelBeranda(self.tabs, klinik)
        self.tabPasien = PanelPasien(self.tabs, klinik, self.perbarui_status)
        self.tabDokter = PanelDokter(self.tabs, klinik, self.perbarui_status)
        self.tabJanji = PanelJanji(self.tabs, klinik, self.perbarui_status)
        self.tabRekam = PanelRekam(self.tabs, klinik, self.perbarui_status)
        for panel, judul in ((self.tabBeranda, "Beranda"), (self.tabPasien, "Pasien"),
                             (self.tabDokter, "Dokter"), (self.tabJanji, "Janji Temu"),
                             (self.tabRekam, "Rekam Medis")):
            self.tabs.add(panel, text=judul)
        self.tabs.bind("<<NotebookTabChanged>>", self.on_tab_berubah)

        self.lblTanggal.configure(text=date.today().strftime("%d-%m-%Y"))
        for panel in (self.tabBeranda, self.tabPasien, self.tabDokter, self.tabJanji, self.tabRekam):
            panel.saat_dibuka()
        self.perbarui_status()

    def on_tab_berubah(self, _event=None):
        self.nametowidget(self.tabs.select()).saat_dibuka()

    def perbarui_status(self):
        r = self.klinik.ringkasan()
        self.lblStatus.configure(
            text=f"Pasien: {r['pasien']}    |    Dokter: {r['dokter']}    |    "
                 f"Janji hari ini: {r['janji_hari_ini']}    |    Menunggu: {r['menunggu']}    |    "
                 f"Pendapatan bulan ini: {rupiah(r['pendapatan_bulan_ini'])}")


if __name__ == "__main__":
    FormUtama(Klinik(Database(DB_PATH))).mainloop()
