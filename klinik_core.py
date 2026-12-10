"""
Inti domain klinik (tanpa framework) - dipakai aplikasi desktop

Konsep OOP yang dipakai:
  - Abstraksi     : Entitas & Orang adalah kelas abstrak (ABC)
  - Pewarisan     : Entitas -> Orang -> Pasien / Dokter ; Entitas -> Janji
  - Enkapsulasi   : atribut privat (_nama, _tanggal_lahir, ...) + property yang
                    memvalidasi data di dalam objek itu sendiri
  - Polimorfisme  : peran() & deskripsi() berbeda di tiap kelas turunan
  - Komposisi     : Klinik memiliki repository; KlinikWeb memiliki Klinik
"""
import sqlite3
from abc import ABC, abstractmethod
from datetime import date
from typing import ClassVar, Optional


DB_PATH = "klinik.db"


class KlinikError(Exception):
    """Kesalahan validasi yang aman ditampilkan ke pengguna."""


def _tanggal(teks, nama_field: str) -> date:
    try:
        return date.fromisoformat(str(teks))
    except ValueError:
        raise KlinikError(f"{nama_field} tidak valid.")


# ======================================================================
# KELAS DOMAIN
# ======================================================================
class Entitas(ABC):
    """Kelas induk semua objek yang disimpan di database."""

    TABEL: ClassVar[str] = ""
    KOLOM: ClassVar[tuple] = ()      # urutan harus sama dengan nilai()
    URUTAN: ClassVar[str] = "id"

    def __init__(self, id: Optional[int] = None):
        self._id = id

    @property
    def id(self) -> Optional[int]:
        return self._id

    @id.setter
    def id(self, nilai: int):
        self._id = nilai

    @abstractmethod
    def nilai(self) -> tuple:
        """Nilai kolom untuk disimpan (urutan = KOLOM)."""

    @classmethod
    @abstractmethod
    def dari_row(cls, row) -> "Entitas":
        """Bangun objek dari satu baris database."""

    @abstractmethod
    def deskripsi(self) -> str:
        """Ringkasan objek dalam satu kalimat."""

    def __repr__(self):
        return f"<{self.__class__.__name__} #{self._id}: {self.deskripsi()}>"


class Orang(Entitas, ABC):
    """Kelas induk abstrak untuk manusia di klinik."""

    def __init__(self, nama: str, id: Optional[int] = None):
        super().__init__(id)
        self._nama = ""
        self.nama = nama          # lewat setter (validasi)

    @property
    def nama(self) -> str:
        return self._nama

    @nama.setter
    def nama(self, nilai: str):
        nilai = (nilai or "").strip()
        if not nilai:
            raise KlinikError(f"Nama {self.peran().lower()} wajib diisi.")
        self._nama = nilai

    @abstractmethod
    def peran(self) -> str:
        """Peran orang ini di klinik."""

    def deskripsi(self) -> str:
        return f"{self.peran()} {self.nama}"


class Pasien(Orang):
    TABEL = "pasien"
    KOLOM = ("nama", "tanggal_lahir", "jenis_kelamin", "telepon", "alamat")
    URUTAN = "nama"
    JENIS_KELAMIN = ("Laki-laki", "Perempuan")

    def __init__(self, nama, tanggal_lahir, jenis_kelamin,
                 telepon="", alamat="", id=None):
        super().__init__(nama, id)
        self.tanggal_lahir = tanggal_lahir
        self.jenis_kelamin = jenis_kelamin
        self.telepon = telepon or ""
        self.alamat = alamat or ""

    @property
    def tanggal_lahir(self) -> date:
        return self._tanggal_lahir

    @tanggal_lahir.setter
    def tanggal_lahir(self, nilai):
        tgl = _tanggal(nilai, "Tanggal lahir")
        if tgl > date.today():
            raise KlinikError("Tanggal lahir tidak boleh di masa depan.")
        self._tanggal_lahir = tgl

    @property
    def jenis_kelamin(self) -> str:
        return self._jenis_kelamin

    @jenis_kelamin.setter
    def jenis_kelamin(self, nilai: str):
        if nilai not in self.JENIS_KELAMIN:
            raise KlinikError("Jenis kelamin tidak valid.")
        self._jenis_kelamin = nilai

    @property
    def umur(self) -> int:
        h, l = date.today(), self._tanggal_lahir
        return h.year - l.year - ((h.month, h.day) < (l.month, l.day))

    def peran(self) -> str:
        return "Pasien"

    def deskripsi(self) -> str:
        return f"{super().deskripsi()} ({self.umur} tahun)"

    def nilai(self):
        return (self.nama, self._tanggal_lahir.isoformat(),
                self._jenis_kelamin, self.telepon, self.alamat)

    @classmethod
    def dari_row(cls, r):
        return cls(r["nama"], r["tanggal_lahir"], r["jenis_kelamin"],
                   r["telepon"], r["alamat"], r["id"])


class Dokter(Orang):
    TABEL = "dokter"
    KOLOM = ("nama", "spesialis", "jadwal")
    URUTAN = "nama"

    def __init__(self, nama, spesialis, jadwal="", id=None):
        super().__init__(nama, id)
        self._spesialis = ""
        self.spesialis = spesialis
        self.jadwal = jadwal or ""

    @property
    def spesialis(self) -> str:
        return self._spesialis

    @spesialis.setter
    def spesialis(self, nilai: str):
        nilai = (nilai or "").strip()
        if not nilai:
            raise KlinikError("Spesialis dokter wajib diisi.")
        self._spesialis = nilai

    def peran(self) -> str:
        return "Dokter"

    def deskripsi(self) -> str:
        return f"{super().deskripsi()}, spesialis {self.spesialis}"

    def nilai(self):
        return (self.nama, self._spesialis, self.jadwal)

    @classmethod
    def dari_row(cls, r):
        return cls(r["nama"], r["spesialis"], r["jadwal"], r["id"])


class Janji(Entitas):
    TABEL = "janji"
    KOLOM = ("pasien_id", "dokter_id", "tanggal", "jam", "keluhan", "status")
    URUTAN = "tanggal DESC, jam"
    MENUNGGU, SELESAI, BATAL = "Menunggu", "Selesai", "Batal"
    DAFTAR_STATUS = (MENUNGGU, SELESAI, BATAL)

    def __init__(self, pasien_id, dokter_id, tanggal, jam,
                 keluhan="", status=MENUNGGU, id=None):
        super().__init__(id)
        self.pasien_id = pasien_id
        self.dokter_id = dokter_id
        self._tanggal = _tanggal(tanggal, "Tanggal janji")
        if not jam:
            raise KlinikError("Jam janji wajib diisi.")
        self.jam = jam
        self.keluhan = keluhan or ""
        self._status = self.MENUNGGU
        self.status = status
        self.nama_pasien = ""     # diisi repository saat JOIN
        self.nama_dokter = ""

    @property
    def tanggal(self) -> date:
        return self._tanggal

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, nilai: str):
        if nilai not in self.DAFTAR_STATUS:
            raise KlinikError("Status tidak valid.")
        self._status = nilai

    @property
    def aktif(self) -> bool:
        return self._status != self.BATAL

    def selesai(self):
        self.status = self.SELESAI

    def batal(self):
        self.status = self.BATAL

    def deskripsi(self) -> str:
        return f"Janji {self._tanggal} {self.jam} ({self._status})"

    def nilai(self):
        return (self.pasien_id, self.dokter_id, self._tanggal.isoformat(),
                self.jam, self.keluhan, self._status)

    @classmethod
    def dari_row(cls, r):
        j = cls(r["pasien_id"], r["dokter_id"], r["tanggal"], r["jam"],
                r["keluhan"], r["status"], r["id"])
        if "nama_pasien" in r.keys():
            j.nama_pasien, j.nama_dokter = r["nama_pasien"], r["nama_dokter"]
        return j


class RekamMedis(Entitas):
    """Catatan hasil pemeriksaan untuk satu janji temu."""

    TABEL = "rekam_medis"
    KOLOM = ("janji_id", "diagnosa", "tindakan", "resep", "biaya")
    URUTAN = "id DESC"

    def __init__(self, janji_id, diagnosa, tindakan="", resep="", biaya=0, id=None):
        super().__init__(id)
        self.janji_id = janji_id
        self._diagnosa = ""
        self.diagnosa = diagnosa
        self.tindakan = tindakan or ""
        self.resep = resep or ""
        self._biaya = 0
        self.biaya = biaya
        self.tanggal = ""          # diisi repository saat JOIN
        self.nama_pasien = ""
        self.nama_dokter = ""

    @property
    def diagnosa(self) -> str:
        return self._diagnosa

    @diagnosa.setter
    def diagnosa(self, nilai: str):
        nilai = (nilai or "").strip()
        if not nilai:
            raise KlinikError("Diagnosa wajib diisi.")
        self._diagnosa = nilai

    @property
    def biaya(self) -> int:
        return self._biaya

    @biaya.setter
    def biaya(self, nilai):
        teks = str(nilai).replace("Rp", "").replace(".", "").replace(",", "").strip()
        if teks == "":
            teks = "0"
        if not teks.isdigit():
            raise KlinikError("Biaya harus berupa angka (rupiah).")
        self._biaya = int(teks)

    def deskripsi(self) -> str:
        return f"Rekam medis janji #{self.janji_id}: {self._diagnosa}"

    def nilai(self):
        return (self.janji_id, self._diagnosa, self.tindakan, self.resep, self._biaya)

    @classmethod
    def dari_row(cls, r):
        rm = cls(r["janji_id"], r["diagnosa"], r["tindakan"], r["resep"], r["biaya"], r["id"])
        if "nama_pasien" in r.keys():
            rm.tanggal, rm.nama_pasien, rm.nama_dokter = (
                r["tanggal"], r["nama_pasien"], r["nama_dokter"])
        return rm


# ======================================================================
# DATABASE & REPOSITORY
# ======================================================================
class Database:
    """Pembungkus koneksi SQLite."""

    def __init__(self, path: str = DB_PATH):
        self.path = path
        self._buat_skema()

    def _koneksi(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def execute(self, sql, params=()) -> int:
        conn = self._koneksi()
        try:
            with conn:
                return conn.execute(sql, params).lastrowid
        finally:
            conn.close()

    def query(self, sql, params=()) -> list:
        conn = self._koneksi()
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    def _buat_skema(self):
        self.execute("""CREATE TABLE IF NOT EXISTS pasien (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL, tanggal_lahir TEXT NOT NULL,
            jenis_kelamin TEXT NOT NULL, telepon TEXT, alamat TEXT)""")
        self.execute("""CREATE TABLE IF NOT EXISTS dokter (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL, spesialis TEXT NOT NULL, jadwal TEXT)""")
        self.execute("""CREATE TABLE IF NOT EXISTS janji (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pasien_id INTEGER NOT NULL REFERENCES pasien(id) ON DELETE CASCADE,
            dokter_id INTEGER NOT NULL REFERENCES dokter(id) ON DELETE CASCADE,
            tanggal TEXT NOT NULL, jam TEXT NOT NULL,
            keluhan TEXT, status TEXT NOT NULL DEFAULT 'Menunggu')""")
        self.execute("""CREATE TABLE IF NOT EXISTS rekam_medis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            janji_id INTEGER NOT NULL UNIQUE REFERENCES janji(id) ON DELETE CASCADE,
            diagnosa TEXT NOT NULL, tindakan TEXT, resep TEXT,
            biaya INTEGER NOT NULL DEFAULT 0)""")


class Repository:
    """Repository generik: bekerja untuk semua turunan Entitas."""

    def __init__(self, db: Database, kelas: type):
        self.db = db
        self.kelas = kelas

    def semua(self) -> list:
        rows = self.db.query(
            f"SELECT * FROM {self.kelas.TABEL} ORDER BY {self.kelas.URUTAN}")
        return [self.kelas.dari_row(r) for r in rows]

    def simpan(self, e: Entitas) -> Entitas:
        k = ", ".join(self.kelas.KOLOM)
        t = ", ".join("?" * len(self.kelas.KOLOM))
        e.id = self.db.execute(
            f"INSERT INTO {self.kelas.TABEL} ({k}) VALUES ({t})", e.nilai())
        return e

    def cari_id(self, id_: int):
        rows = self.db.query(f"SELECT * FROM {self.kelas.TABEL} WHERE id = ?", (id_,))
        return self.kelas.dari_row(rows[0]) if rows else None

    def perbarui(self, e: Entitas):
        isi = ", ".join(f"{k}=?" for k in self.kelas.KOLOM)
        self.db.execute(
            f"UPDATE {self.kelas.TABEL} SET {isi} WHERE id = ?", e.nilai() + (e.id,))

    def hapus(self, id_: int):
        self.db.execute(f"DELETE FROM {self.kelas.TABEL} WHERE id = ?", (id_,))

    def jumlah(self) -> int:
        return self.db.query(f"SELECT COUNT(*) c FROM {self.kelas.TABEL}")[0]["c"]


class PasienRepository(Repository):
    def __init__(self, db):
        super().__init__(db, Pasien)

    def cari(self, kata: str) -> list:
        rows = self.db.query(
            "SELECT * FROM pasien WHERE nama LIKE ? ORDER BY nama", (f"%{kata}%",))
        return [Pasien.dari_row(r) for r in rows]


class DokterRepository(Repository):
    def __init__(self, db):
        super().__init__(db, Dokter)


class JanjiRepository(Repository):
    _SELECT = """SELECT j.*, p.nama AS nama_pasien, d.nama AS nama_dokter
                 FROM janji j JOIN pasien p ON p.id = j.pasien_id
                              JOIN dokter d ON d.id = j.dokter_id"""

    def __init__(self, db):
        super().__init__(db, Janji)

    def semua(self) -> list:
        rows = self.db.query(self._SELECT + " ORDER BY j.tanggal DESC, j.jam")
        return [Janji.dari_row(r) for r in rows]

    def pada_tanggal(self, tgl: date) -> list:
        rows = self.db.query(
            self._SELECT + " WHERE j.tanggal = ? ORDER BY j.jam", (tgl.isoformat(),))
        return [Janji.dari_row(r) for r in rows]

    def cari_id(self, id_: int) -> Optional[Janji]:
        rows = self.db.query(self._SELECT + " WHERE j.id = ?", (id_,))
        return Janji.dari_row(rows[0]) if rows else None

    def belum_direkam(self) -> list:
        rows = self.db.query(
            self._SELECT + " WHERE j.status != 'Batal'"
            " AND j.id NOT IN (SELECT janji_id FROM rekam_medis)"
            " ORDER BY j.tanggal DESC, j.jam")
        return [Janji.dari_row(r) for r in rows]

    def bentrok(self, dokter_id: int, tgl: date, jam: str) -> bool:
        return bool(self.db.query(
            "SELECT 1 FROM janji WHERE dokter_id=? AND tanggal=? AND jam=?"
            " AND status != 'Batal'", (dokter_id, tgl.isoformat(), jam)))

    def perbarui_status(self, j: Janji):
        self.db.execute("UPDATE janji SET status=? WHERE id=?", (j.status, j.id))

    def jumlah_menunggu(self) -> int:
        return self.db.query(
            "SELECT COUNT(*) c FROM janji WHERE status='Menunggu'")[0]["c"]


class RekamRepository(Repository):
    _SELECT = """SELECT r.*, j.tanggal AS tanggal, p.nama AS nama_pasien, d.nama AS nama_dokter
                 FROM rekam_medis r JOIN janji j ON j.id = r.janji_id
                                    JOIN pasien p ON p.id = j.pasien_id
                                    JOIN dokter d ON d.id = j.dokter_id"""

    def __init__(self, db):
        super().__init__(db, RekamMedis)

    def semua(self) -> list:
        rows = self.db.query(self._SELECT + " ORDER BY j.tanggal DESC, r.id DESC")
        return [RekamMedis.dari_row(r) for r in rows]

    def ada_untuk_janji(self, janji_id: int) -> bool:
        return bool(self.db.query(
            "SELECT 1 FROM rekam_medis WHERE janji_id = ?", (janji_id,)))

    def total_biaya(self, awalan_tanggal: str = "") -> int:
        return self.db.query(
            "SELECT COALESCE(SUM(r.biaya), 0) t FROM rekam_medis r"
            " JOIN janji j ON j.id = r.janji_id WHERE j.tanggal LIKE ?",
            (awalan_tanggal + "%",))[0]["t"]

    def riwayat_pasien(self, pasien_id: int) -> list:
        """Semua janji seorang pasien (beserta rekam medis bila ada)."""
        rows = self.db.query(
            "SELECT j.tanggal, d.nama AS dokter, j.keluhan, j.status,"
            " r.diagnosa, r.tindakan, r.resep, r.biaya"
            " FROM janji j JOIN dokter d ON d.id = j.dokter_id"
            " LEFT JOIN rekam_medis r ON r.janji_id = j.id"
            " WHERE j.pasien_id = ? ORDER BY j.tanggal DESC, j.jam", (pasien_id,))
        return [tuple(r) for r in rows]


# ======================================================================
# KELAS KLINIK (aturan bisnis)
# ======================================================================
class Klinik:
    """Fasad: satu pintu untuk semua operasi klinik."""

    def __init__(self, db: Database):
        self.pasien = PasienRepository(db)
        self.dokter = DokterRepository(db)
        self.janji = JanjiRepository(db)
        self.rekam = RekamRepository(db)

    def daftarkan_pasien(self, pasien: Pasien) -> Pasien:
        return self.pasien.simpan(pasien)

    def tambah_dokter(self, dokter: Dokter) -> Dokter:
        return self.dokter.simpan(dokter)

    def buat_janji(self, janji: Janji) -> Janji:
        if janji.tanggal < date.today():
            raise KlinikError("Tanggal janji tidak boleh di masa lalu.")
        if self.janji.bentrok(janji.dokter_id, janji.tanggal, janji.jam):
            raise KlinikError("Dokter sudah punya janji pada tanggal & jam tersebut.")
        return self.janji.simpan(janji)

    def ubah_status_janji(self, id_: int, status: str):
        janji = self.janji.cari_id(id_)
        if janji is None:
            raise KlinikError("Janji tidak ditemukan.")
        janji.status = status
        self.janji.perbarui_status(janji)

    def perbarui_pasien(self, pasien: Pasien):
        self.pasien.perbarui(pasien)

    def perbarui_dokter(self, dokter: Dokter):
        self.dokter.perbarui(dokter)

    def simpan_rekam(self, rekam: RekamMedis) -> RekamMedis:
        """Simpan rekam medis dan tandai janjinya Selesai."""
        if self.rekam.ada_untuk_janji(rekam.janji_id):
            raise KlinikError("Janji ini sudah memiliki rekam medis.")
        janji = self.janji.cari_id(rekam.janji_id)
        if janji is None or not janji.aktif:
            raise KlinikError("Janji tidak ditemukan atau sudah dibatalkan.")
        self.rekam.simpan(rekam)
        janji.selesai()
        self.janji.perbarui_status(janji)
        return rekam

    def ringkasan(self) -> dict:
        hari_ini = date.today()
        return {
            "pasien": self.pasien.jumlah(),
            "dokter": self.dokter.jumlah(),
            "janji_hari_ini": len(self.janji.pada_tanggal(hari_ini)),
            "menunggu": self.janji.jumlah_menunggu(),
            "pendapatan_bulan_ini": self.rekam.total_biaya(hari_ini.strftime("%Y-%m")),
        }
