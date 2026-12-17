"""
Engine sizing tube sanitary/higienis (ASME BPE) - murni SI, tanpa schema.

Ini pelengkap modul process piping B31.3, BUKAN penggantinya. Dua sistem
sizing yang berbeda:

    Process piping   NPS + Schedule (ASME B36.10M/B36.19M), tebal dinding
                     dari B31.3. Yang menentukan: kekuatan menahan tekanan.
    Sanitary tubing  OD tube + wall gauge (ASME BPE / ASTM A270). Yang
                     menentukan: kebersihan - permukaan halus, bebas celah,
                     bisa didrain, bisa di-CIP/SIP. Tekanan hampir selalu
                     bukan faktor pembatas pada tube dinding tipis ini.

Status data dimensi:
    Tabel dimensi tube di bawah berstatus "indicative": ASME BPE Tabel DT-3
    dan ASTM A270 adalah standar berbayar yang TIDAK bisa saya verifikasi
    langsung. Angkanya adalah dimensi tube sanitary yang lazim dipublikasi
    industri. Cocokkan ke standar edisi proyek Anda sebelum dipakai untuk
    fabrikasi.

--------------------------------------------------------------------
Dasar literatur untuk kriteria dead-leg (bagian yang paling penting)
--------------------------------------------------------------------
Dua studi independen di Dublin City University sama-sama menyimpulkan
aturan 6D tidak memadai:

1. Corcoran, B.G. (2003), "Pharmaceutical Water Systems and the 6D-Rule:
   A Computational Fluid Dynamics Analysis", MEng thesis, Dublin City
   University. http://doras.dcu.ie/17235/
   CFD + visualisasi dye/hydrogen-bubble pada tee 50 mm, kecepatan loop
   0,5-2,0 m/s, dead-leg 1D-6D. Kesimpulan verbatim: "The 6D-rule was
   found to be industrially irrelevant. 1 to 2D configurations should be
   used to avoid stagnation." Juga: tidak ada satu pun konfigurasi yang
   menghasilkan wall shear stress tinggi di dalam branch, mengecilkan
   diameter branch justru MENAMBAH stagnasi, dan semua konfigurasi
   menyisakan air diam ("all configurations had some quiescent water").

2. Austen, B.L. (2005), "Pharmaceutical Water Systems: A Thermal-Fluid
   Analysis of Pipe Dead-Legs", MEng thesis, Dublin City University.
   http://doras.dcu.ie/17237/
   Rig eksperimen, dead-leg 2D/4D/6D. Kesimpulan verbatim: "The 6d rule
   was shown to be inadequate for both fluid mixing and loop temperature
   penetration." Loop 80 C menyisakan dasar dead-leg 6D pada 45 C setelah
   dua jam - artinya dead-leg panjang tidak ikut tersanitasi panas.

Implikasi desain yang dipakai modul ini: dead-leg tidak pernah bersih
karena gesekan aliran. Yang menembus branch adalah sirkulasi lemah dan
panas, bukan shear. Karena itu batasnya panjang (L/d), bukan kecepatan.
"""
from __future__ import annotations

import json
import math
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

MM_PER_IN = 25.4

# --------------------------------------------------------------- dimensi
# Tabel dimensi TIDAK di-hardcode: seluruh standar yang mengaturnya berbayar
# (ASME BPE DT-3, ASTM A270 untuk seri inci; ISO 2037, DIN 11850, BS 4825
# untuk seri metrik) dan tak satu pun dapat diverifikasi. Karena itu tabelnya
# ditaruh di file data yang bisa diedit user - pola yang sama dengan
# data/allowable_stress.json - supaya pemakai bisa mencocokkannya ke salinan
# standar miliknya, menandainya 'verified', atau menambahkan seri metrik
# sendiri tanpa menyentuh kode.
DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "sanitary_tubes.json"

_cache: dict | None = None
_cache_mtime: float | None = None
_lock = threading.Lock()

# Faktor konversi Ra -> kekasaran ekivalen sand-grain (ks).
#
# Colebrook/Moody membutuhkan ks (kekasaran butir pasir Nikuradse), BUKAN Ra
# (rata-rata aritmetik simpangan profil) yang dikeluarkan profilometer dan
# dipakai spesifikasi ASME BPE. Keduanya besaran berbeda dan Ra selalu lebih
# kecil, sehingga memakai Ra mentah meremehkan gesekan.
#
# Nilai 5,683 dilaporkan Adams, Grant & Watson (2012), "A Simple Algorithm to
# Relate Measured Surface Roughness to Equivalent Sand-grain Roughness",
# Int. J. Mechanical Engineering and Mechatronics, diturunkan dari geometri
# susunan bola berukuran sama berpola heksagonal (konfigurasi butir pasir
# ideal). doi:10.11159/ijmem.2012.008
#
# STATUS: teks lengkap makalah tidak dapat diakses (berbayar/403), dan
# rekonstruksi geometri saya sendiri TIDAK mereproduksi angka ini - beberapa
# varian susunan bola memberi rasio 11-21, bukan 5,68. Jadi konstanta ini
# dipakai apa adanya dari laporan sekunder, belum terverifikasi mandiri.
#
# Kenapa tetap dipakai: arahnya konservatif (ks > Ra -> f lebih besar -> dP
# lebih besar), dan dampak praktisnya kecil - lihat hydraulic_regime(): pada
# tube dipoles, ks+ selalu < 5 sehingga aliran tetap hydraulically smooth dan
# selisih faktor gesekan antara memakai Ra dan ks di bawah 3%.
KS_OVER_RA = 5.683
KS_OVER_RA_STATUS = "indicative"

# Kekasaran permukaan dalam, dari kelas surface finish ASME BPE.
SURFACE_FINISHES: dict[str, dict] = {
    "SF1 (mill finish, tanpa poles)": {"ra_um": 0.51, "note": "Batas Ra 20 microinch."},
    "SF4 (mechanically polished)": {"ra_um": 0.51, "note": "Ra <= 20 microinch, lazim bioproses."},
    "SF3 (mechanically polished)": {"ra_um": 0.38, "note": "Ra <= 15 microinch."},
    "SF2 (mechanically polished)": {"ra_um": 0.64, "note": "Ra <= 25 microinch."},
    "SF5 (electropolished)": {"ra_um": 0.51, "note": "Ra <= 20 microinch + elektropolis."},
    "SF6 (electropolished)": {"ra_um": 0.38, "note": "Ra <= 15 microinch + elektropolis."},
}
DEFAULT_FINISH = "SF4 (mechanically polished)"


class SanitaryError(ValueError):
    pass


@dataclass
class Tube:
    label: str
    od_mm: float
    wall_mm: float
    id_mm: float
    area_m2: float
    series: str = ""
    status: str = "indicative"

    def to_dict(self) -> dict:
        return asdict(self)


def _load() -> dict:
    global _cache, _cache_mtime
    with _lock:
        if not DATA_FILE.is_file():
            raise SanitaryError(
                "File dimensi tube tidak ditemukan di {}. Kembalikan file "
                "tersebut, atau pakai tube kustom (OD + wall manual).".format(
                    DATA_FILE))
        mtime = DATA_FILE.stat().st_mtime
        if _cache is None or _cache_mtime != mtime:
            try:
                _cache = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise SanitaryError(
                    "File {} bukan JSON yang valid: {}".format(
                        DATA_FILE.name, exc)) from exc
            _cache_mtime = mtime
        return _cache


def _series(name: str | None = None) -> tuple[str, dict]:
    data = _load()
    all_series = data.get("series") or {}
    if not all_series:
        raise SanitaryError(
            "File {} tidak memuat satu pun seri tube.".format(DATA_FILE.name))
    key = name or data.get("default_series") or next(iter(all_series))
    spec = all_series.get(key)
    if spec is None:
        raise SanitaryError(
            "Seri tube {!r} tidak ada. Yang tersedia: {}.".format(
                key, ", ".join(sorted(all_series))))
    return key, spec


def _build(row: dict, series_key: str, status: str) -> Tube:
    try:
        label = str(row["label"])
        od = float(row["od_mm"])
        wall = float(row["wall_mm"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SanitaryError(
            "Baris tube tidak lengkap di {} (butuh label, od_mm, wall_mm): "
            "{!r}".format(DATA_FILE.name, row)) from exc
    if od <= 0 or wall <= 0:
        raise SanitaryError(
            "OD dan wall tube {!r} harus > 0.".format(label))
    idm = od - 2.0 * wall
    if idm <= 0:
        raise SanitaryError(
            "Tube {!r}: dinding {:.3g} mm terlalu tebal untuk OD {:.3g} mm "
            "(ID <= 0).".format(label, wall, od))
    return Tube(label, od, wall, idm,
                math.pi * (idm / 1000.0) ** 2 / 4.0, series_key, status)


def tube(label: str, series: str | None = None) -> Tube:
    key, spec = _series(series)
    status = spec.get("status", "indicative")
    for row in spec.get("tubes", []):
        if str(row.get("label")) == label:
            return _build(row, key, status)
    raise SanitaryError(
        "Ukuran tube {!r} tidak ada di seri {!r}.".format(label, key))


def all_tubes(series: str | None = None) -> list[Tube]:
    key, spec = _series(series)
    status = spec.get("status", "indicative")
    rows = spec.get("tubes", [])
    if not rows:
        raise SanitaryError("Seri tube {!r} kosong.".format(key))
    tubes = [_build(r, key, status) for r in rows]
    return sorted(tubes, key=lambda t: t.od_mm)


def custom_tube(od_mm: float, wall_mm: float, label: str | None = None) -> Tube:
    """Tube di luar tabel - untuk seri yang belum dimasukkan user."""
    return _build({"label": label or "Custom {:.4g}x{:.4g}".format(od_mm, wall_mm),
                   "od_mm": od_mm, "wall_mm": wall_mm}, "custom", "manual")


def series_list() -> list[dict]:
    data = _load()
    out = []
    for key, spec in (data.get("series") or {}).items():
        out.append({"key": key, "label": spec.get("label", key),
                    "standard": spec.get("standard", ""),
                    "status": spec.get("status", "indicative"),
                    "count": len(spec.get("tubes", []))})
    return out


def default_series() -> str:
    return _series()[0]


# ------------------------------------------------------- kriteria service
# v_min: batas bawah kecepatan. v_max: batas atas.
# Catatan penting soal v_min ada di docstring deadleg_penetration().
SANITARY_SERVICES: dict[str, dict] = {
    "wfi_loop": {
        "label": "Loop WFI / purified water (resirkulasi)",
        "v_min": 1.0, "v_max": 3.0,
        "basis": "Praktik industri farmasi 1,0-3,0 m/s (Austen 2005 s.1.8.2, "
                 "mengutip literatur sistem air kemurnian tinggi).",
        "requires_deadleg_check": True,
    },
    "cip_supply": {
        "label": "Suplai CIP (larutan pembersih)",
        "v_min": 1.5, "v_max": 3.0,
        "basis": "Aliran turbulen penuh untuk aksi mekanis CIP. Nilai praktik, "
                 "bukan ambang terverifikasi - lihat peringatan modul.",
        "requires_deadleg_check": True,
    },
    "cip_return": {
        "label": "Return CIP (bisa membawa udara)",
        "v_min": 1.5, "v_max": 4.5,
        "basis": "Return sering dua-fasa; kecepatan lebih tinggi diizinkan "
                 "untuk menyapu udara dan soil.",
        "requires_deadleg_check": True,
    },
    "product_general": {
        "label": "Produk umum (cairan encer)",
        "v_min": 0.9, "v_max": 3.0,
        "basis": "Batas atas menahan kehilangan tekanan dan aerasi; batas "
                 "bawah menghindari pengendapan.",
        "requires_deadleg_check": True,
    },
    "product_shear_sensitive": {
        "label": "Produk sensitif shear (kultur sel, emulsi, yoghurt)",
        "v_min": 0.5, "v_max": 1.5,
        "basis": "Batas atas ditekan untuk membatasi shear pada produk. "
                 "Konsekuensinya CIP TIDAK boleh memakai kecepatan produk.",
        "requires_deadleg_check": True,
    },
    "gravity_drain": {
        "label": "Drain gravitasi / line pengosongan",
        "v_min": None, "v_max": 1.5,
        "basis": "Aliran tidak penuh; yang menentukan kemiringan, bukan kecepatan.",
        "requires_deadleg_check": False,
    },
}


def service_list() -> list[dict]:
    out = []
    for key, s in SANITARY_SERVICES.items():
        out.append({"key": key, "label": s["label"],
                    "v_min": s["v_min"], "v_max": s["v_max"],
                    "basis": s["basis"]})
    return out


# --------------------------------------------------------------- dead-leg
def deadleg_penetration(l_over_d: float, reynolds_loop: float) -> float:
    """
    Kedalaman penetrasi loop ke dalam dead-leg, dinormalkan (lp/d).

    Korelasi Austen (2005) pers. 4, dari regresi non-linear data rig
    eksperimen dead-leg 2D/4D/6D pada loop 50 mm:

        lp/d = C * (L/d)^0.72 * Re^0.29        R^2 = 0,91

    Koefisien C: tesisnya MENCETAK "0,05", tetapi angka itu tidak
    mereproduksi tabel prediksi tesis itu sendiri (Tabel 3.13-3.15) -
    meleset sistematis ~9,6%. Regresi ulang terhadap ke-19 titik data
    prediksi di tabel-tabel tersebut memberi C = 0,0456, yang cocok
    dengan galat maksimum 0,69%. Nilai itulah yang dipakai di sini;
    eksponen 0,72 dan 0,29 terkonfirmasi persis.

    Rentang validitas data asal: Re 2,5e4-2,0e5, L/d 2-6, air panas,
    loop 50 mm. Di luar itu hasilnya ekstrapolasi.

    Yang dilaporkan bukan "kebersihan" melainkan seberapa dalam fluida
    loop masih bersirkulasi. Sisa panjangnya adalah zona diam.
    """
    if l_over_d <= 0:
        raise SanitaryError("Rasio L/d dead-leg harus > 0.")
    if reynolds_loop <= 0:
        raise SanitaryError("Reynolds loop harus > 0.")
    return 0.0456 * (l_over_d ** 0.72) * (reynolds_loop ** 0.29)


DEADLEG_CORRELATION_RE_MIN = 2.5e4
DEADLEG_CORRELATION_RE_MAX = 2.0e5
DEADLEG_CORRELATION_LD_MAX = 6.0


@dataclass
class DeadlegResult:
    l_over_d: float
    branch_id_mm: float
    branch_length_mm: float
    reynolds_loop: float
    penetration_ratio: float          # lp/d prediksi
    penetration_mm: float
    stagnant_mm: float                # bagian yang tidak tersirkulasi
    fully_penetrated: bool
    status: str
    message: str
    warnings: list[str] = field(default_factory=list)
    extrapolated: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_deadleg(branch_id_m: float,
                     branch_length_m: float,
                     reynolds_loop: float,
                     branch_is_reduced: bool = False) -> DeadlegResult:
    """
    Evaluasi satu dead-leg terhadap kriteria L/d dan korelasi penetrasi.

    Batas L/d <= 2 dipakai (bukan 6) karena dua studi independen
    menyimpulkan 6D tidak memadai - lihat docstring modul.
    """
    if branch_id_m <= 0:
        raise SanitaryError("Diameter dalam branch harus > 0.")
    if branch_length_m < 0:
        raise SanitaryError("Panjang dead-leg tidak boleh negatif.")

    d_mm = branch_id_m * 1000.0
    l_mm = branch_length_m * 1000.0
    ld = l_mm / d_mm if d_mm else 0.0

    warnings: list[str] = []
    extrapolated = False
    if reynolds_loop < DEADLEG_CORRELATION_RE_MIN:
        extrapolated = True
        warnings.append(
            "Re loop {:.3g} di bawah rentang data korelasi ({:.1g}). "
            "Penetrasi yang dilaporkan adalah ekstrapolasi.".format(
                reynolds_loop, DEADLEG_CORRELATION_RE_MIN))
    elif reynolds_loop > DEADLEG_CORRELATION_RE_MAX:
        extrapolated = True
        warnings.append(
            "Re loop {:.3g} di atas rentang data korelasi ({:.1g}). "
            "Penetrasi yang dilaporkan adalah ekstrapolasi.".format(
                reynolds_loop, DEADLEG_CORRELATION_RE_MAX))
    if ld > DEADLEG_CORRELATION_LD_MAX:
        extrapolated = True
        warnings.append(
            "L/d {:.2f} di atas rentang data korelasi (maks {:.0f}).".format(
                ld, DEADLEG_CORRELATION_LD_MAX))

    lp_ratio = deadleg_penetration(ld, reynolds_loop) if ld > 0 else 0.0
    lp_mm = min(lp_ratio * d_mm, l_mm)
    stagnant = max(l_mm - lp_mm, 0.0)
    full = lp_ratio >= ld

    if ld <= 2.0:
        status = "PASS"
        msg = ("L/d = {:.2f} memenuhi batas 2D. Ini konfigurasi paling "
               "efektif menurut Austen (2005), tapi tetap bukan jaminan "
               "bebas zona diam.".format(ld))
    elif ld <= 6.0:
        status = "FAIL"
        msg = ("L/d = {:.2f} melewati batas 2D. Masih memenuhi aturan lama "
               "6D, tetapi 6D disimpulkan tidak memadai oleh Corcoran (2003) "
               "maupun Austen (2005).".format(ld))
    else:
        status = "FAIL"
        msg = ("L/d = {:.2f} melewati bahkan aturan lama 6D. Zona diam "
               "hampir pasti besar.".format(ld))

    warnings.append(
        "Dead-leg tidak dibersihkan oleh gesekan aliran: Corcoran (2003) "
        "menemukan tidak ada konfigurasi yang menghasilkan wall shear stress "
        "tinggi di dalam branch. Andalkan aksi kimia dan panas, bukan "
        "kecepatan loop.")
    if not full:
        warnings.append(
            "Prediksi menyisakan {:.0f} mm ({:.0f}% panjang branch) di luar "
            "zona sirkulasi.".format(stagnant, 100.0 * stagnant / l_mm)
            if l_mm > 0 else "Panjang branch nol.")
    elif ld > 2.0:
        # Kasus halus: korelasi termal bilang tembus penuh, tapi kriteria
        # panjang tetap gagal. Bukan kontradiksi - dua hal yang berbeda.
        warnings.append(
            "Zona diam terprediksi nol karena Re loop tinggi, tetapi L/d "
            "tetap gagal. Bukan kontradiksi: korelasi ini mengukur penetrasi "
            "SIRKULASI/PANAS, bukan kebersihan. Corcoran (2003) menemukan "
            "wall shear di dalam branch tetap rendah pada semua konfigurasi, "
            "jadi tembusnya sirkulasi tidak berarti dead-leg ikut tergosok "
            "bersih.")
    if branch_is_reduced:
        warnings.append(
            "Branch berdiameter lebih kecil dari loop: Corcoran (2003) "
            "menemukan pengecilan diameter branch JUSTRU menambah stagnasi, "
            "bukan mengurangi.")

    return DeadlegResult(
        l_over_d=ld, branch_id_mm=d_mm, branch_length_mm=l_mm,
        reynolds_loop=reynolds_loop, penetration_ratio=lp_ratio,
        penetration_mm=lp_mm, stagnant_mm=stagnant, fully_penetrated=full,
        status=status, message=msg, warnings=warnings,
        extrapolated=extrapolated)


# ------------------------------------------------------- rezim kekasaran
def ks_from_ra(ra_m: float) -> float:
    """Kekasaran ekivalen sand-grain dari Ra. Lihat catatan KS_OVER_RA."""
    if ra_m < 0:
        raise SanitaryError("Ra tidak boleh negatif.")
    return KS_OVER_RA * ra_m


def hydraulic_regime(ks_m: float, id_m: float, reynolds: float,
                     friction_factor: float) -> tuple[float, str, str]:
    """
    (ks_plus, rezim, pesan) - apakah dinding terasa halus oleh aliran.

    ks+ = (ks/D) * Re * sqrt(f/8), yaitu kekasaran diukur dalam satuan
    panjang viskos. Batas baku: ks+ < 5 hydraulically smooth (kekasaran
    tenggelam di sublapisan viskos dan tidak menambah gesekan sama sekali),
    5-70 transisi, > 70 fully rough.

    Ini yang membuat perdebatan Ra-vs-ks jadi tidak kritis untuk tube
    dipoles: selama ks+ < 5, faktor gesekannya adalah nilai smooth-tube
    berapa pun nilai kekasaran yang dipakai.
    """
    if id_m <= 0 or reynolds <= 0 or friction_factor <= 0:
        raise SanitaryError("ID, Re, dan faktor gesekan harus > 0.")
    ks_plus = (ks_m / id_m) * reynolds * math.sqrt(friction_factor / 8.0)
    if ks_plus < 5.0:
        return ks_plus, "smooth", (
            "ks+ = {:.2f} < 5: dinding hydraulically smooth, kekasaran "
            "tenggelam dalam sublapisan viskos. Faktor gesekan praktis sama "
            "dengan tube mulus sempurna, sehingga ketidakpastian nilai Ra "
            "maupun konversi Ra->ks tidak mempengaruhi hasil.".format(ks_plus))
    if ks_plus < 70.0:
        return ks_plus, "transitional", (
            "ks+ = {:.1f}: rezim transisi, kekasaran mulai menambah gesekan. "
            "Nilai Ra dan konversinya kini berpengaruh.".format(ks_plus))
    return ks_plus, "fully_rough", (
        "ks+ = {:.0f} > 70: fully rough. Tidak lazim untuk tube higienis - "
        "periksa kembali nilai Ra dan diameter.".format(ks_plus))


# --------------------------------------------------------- hold-up volume
@dataclass
class HoldupResult:
    line_volume_l: float
    deadleg_volume_l: float
    total_volume_l: float
    stagnant_volume_l: float      # bagian dead-leg di luar zona sirkulasi
    stagnant_fraction: float      # terhadap total
    turnover_s: float | None      # waktu satu penggantian isi line
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def holdup(area_m2: float,
           length_m: float,
           deadlegs: list[DeadlegResult],
           volumetric_flow_m3s: float | None = None) -> HoldupResult:
    """
    Isi internal line: berapa liter produk tertinggal, dan berapa yang diam.

    Semuanya geometri murni (V = A x L), kecuali `stagnant_volume_l` yang
    memakai kedalaman penetrasi dari korelasi Austen - lihat
    deadleg_penetration(). Volume fitting tidak dihitung terpisah karena
    fitting higienis bore-matched punya bore yang sama dengan tube, jadi
    sudah terwakili panjang lurusnya.

    Gunanya: produk yang hilang saat changeover, volume bilas, dan charge
    larutan CIP. Yang perlu diperhatikan adalah `stagnant_volume_l` - itu
    isi yang TIDAK ikut tergantikan saat line dibilas.
    """
    if area_m2 <= 0 or length_m < 0:
        raise SanitaryError("Luas penampang harus > 0 dan panjang >= 0.")

    line_l = area_m2 * length_m * 1000.0
    dl_l = 0.0
    stag_l = 0.0
    for d in deadlegs:
        a_branch = math.pi * (d.branch_id_mm / 1000.0) ** 2 / 4.0
        dl_l += a_branch * (d.branch_length_mm / 1000.0) * 1000.0
        stag_l += a_branch * (d.stagnant_mm / 1000.0) * 1000.0

    total = line_l + dl_l
    frac = (stag_l / total) if total > 0 else 0.0
    turnover = None
    if volumetric_flow_m3s and volumetric_flow_m3s > 0:
        turnover = (total / 1000.0) / volumetric_flow_m3s

    if stag_l <= 0:
        msg = ("Tidak ada volume diam terprediksi. Ingat ini prediksi "
               "sirkulasi, bukan jaminan tergantikan bersih - Corcoran "
               "(2003) tetap menemukan air diam di semua konfigurasi.")
    else:
        msg = ("{:.3g} L ({:.1f}% dari total) diperkirakan tidak ikut "
               "tergantikan saat line dibilas, karena berada di luar zona "
               "sirkulasi dead-leg.".format(stag_l, frac * 100.0))

    return HoldupResult(line_l, dl_l, total, stag_l, frac, turnover, msg)


# ------------------------------------------------------------ sanitasi panas
SELF_SANITIZING_C = 80.0


def thermal_note(loop_temp_c: float | None) -> tuple[str, str]:
    """(status, pesan) untuk suhu loop terhadap ambang self-sanitizing."""
    if loop_temp_c is None:
        return "N/A", "Suhu loop tidak diisi."
    if loop_temp_c >= SELF_SANITIZING_C:
        return "PASS", (
            "Loop {:.0f} C memenuhi ambang self-sanitizing 80 C. Ingat "
            "temuan Austen (2005): dengan loop 80 C, dasar dead-leg 6D "
            "hanya mencapai 45 C setelah 2 jam - dead-leg panjang tidak "
            "ikut tersanitasi.".format(loop_temp_c))
    if loop_temp_c >= 65.0:
        return "WARN", (
            "Loop {:.0f} C di bawah ambang self-sanitizing 80 C yang "
            "dipakai untuk menahan <10 CFU/100 mL.".format(loop_temp_c))
    if loop_temp_c >= 20.0:
        return "WARN", (
            "Loop {:.0f} C berada di rentang yang mendukung pertumbuhan "
            "bakteri. Sistem ambient perlu sanitasi periodik.".format(
                loop_temp_c))
    return "PASS", "Loop {:.0f} C (sistem dingin).".format(loop_temp_c)


# ------------------------------------------------------------- peringatan
VELOCITY_CAVEAT = (
    "Kecepatan bukan pengendali biofilm. Austen (2005) s.1.10.3 mencatat "
    "aturan jempol 0,3 m/s aslinya adalah pedoman CIP yang salah "
    "diterapkan ke loop resirkulasi, dan menyimpulkan tidak ada satu "
    "kecepatan pun yang bisa dipakai untuk mengendalikan biofilm. Sebabnya "
    "fisis: di sublapisan laminar dekat dinding, shear-nya tetap tidak "
    "cukup untuk melepas sel bakteri berapa pun kecepatan rata-ratanya. "
    "Batas kecepatan di sini mencegah stagnasi dan mendukung CIP - bukan "
    "menghapus biofilm."
)
