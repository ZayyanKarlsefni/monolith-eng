"""
Data dimensi pipa: ASME B36.10M (welded & seamless wrought steel pipe)
dan ASME B36.19M (stainless steel pipe).

Semua nilai dalam milimeter, sesuai tabel metrik standar.
ID = OD - 2*t  (nominal, tanpa mill tolerance / corrosion allowance).

Catatan engineering:
  - Untuk hidraulik, ID nominal inilah yang dipakai. Mill tolerance (+/-12.5%)
    dan corrosion allowance masuk di modul wall-thickness (ASME B31.3),
    bukan di sini.
  - Schedule "S" (5S/10S/40S/80S) adalah B36.19M untuk stainless.
    Schedule angka polos adalah B36.10M untuk carbon/alloy steel.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

# ------------------------------------------------------------------ OD (mm)
OD_MM: dict[str, float] = {
    "1/8": 10.3, "1/4": 13.7, "3/8": 17.1, "1/2": 21.3, "3/4": 26.7,
    "1": 33.4, "1-1/4": 42.2, "1-1/2": 48.3, "2": 60.3, "2-1/2": 73.0,
    "3": 88.9, "3-1/2": 101.6, "4": 114.3, "5": 141.3, "6": 168.3,
    "8": 219.1, "10": 273.0, "12": 323.8, "14": 355.6, "16": 406.4,
    "18": 457.0, "20": 508.0, "22": 559.0, "24": 610.0, "26": 660.0,
    "28": 711.0, "30": 762.0, "32": 813.0, "34": 864.0, "36": 914.0,
    "38": 965.0, "40": 1016.0, "42": 1067.0, "44": 1118.0, "46": 1168.0,
    "48": 1219.0,
}

# Urutan NPS untuk iterasi naik saat auto-select
NPS_ORDER: list[str] = list(OD_MM.keys())

# ------------------------------------------------------- wall thickness (mm)
# nps -> {schedule: wall}
WALL_MM: dict[str, dict[str, float]] = {
    "1/8":   {"5S": 1.24, "10S": 1.73, "40": 1.73, "80": 2.41},
    "1/4":   {"5S": 1.65, "10S": 2.24, "40": 2.24, "80": 3.02},
    "3/8":   {"5S": 1.65, "10S": 2.31, "40": 2.31, "80": 3.20},
    "1/2":   {"5S": 1.65, "10S": 2.11, "40": 2.77, "80": 3.73,
              "160": 4.78, "XXS": 7.47},
    "3/4":   {"5S": 1.65, "10S": 2.11, "40": 2.87, "80": 3.91,
              "160": 5.56, "XXS": 7.82},
    "1":     {"5S": 1.65, "10S": 2.77, "40": 3.38, "80": 4.55,
              "160": 6.35, "XXS": 9.09},
    "1-1/4": {"5S": 1.65, "10S": 2.77, "40": 3.56, "80": 4.85,
              "160": 6.35, "XXS": 9.70},
    "1-1/2": {"5S": 1.65, "10S": 2.77, "40": 3.68, "80": 5.08,
              "160": 7.14, "XXS": 10.15},
    "2":     {"5S": 1.65, "10S": 2.77, "40": 3.91, "80": 5.54,
              "160": 8.74, "XXS": 11.07},
    "2-1/2": {"5S": 2.11, "10S": 3.05, "40": 5.16, "80": 7.01,
              "160": 9.53, "XXS": 14.02},
    "3":     {"5S": 2.11, "10S": 3.05, "40": 5.49, "80": 7.62,
              "160": 11.13, "XXS": 15.24},
    "3-1/2": {"5S": 2.11, "10S": 3.05, "40": 5.74, "80": 8.08,
              "XXS": 16.15},
    "4":     {"5S": 2.11, "10S": 3.05, "40": 6.02, "80": 8.56,
              "120": 11.13, "160": 13.49, "XXS": 17.12},
    "5":     {"5S": 2.77, "10S": 3.40, "40": 6.55, "80": 9.53,
              "120": 12.70, "160": 15.88, "XXS": 19.05},
    "6":     {"5S": 2.77, "10S": 3.40, "40": 7.11, "80": 10.97,
              "120": 14.27, "160": 18.26, "XXS": 21.95},
    "8":     {"5S": 2.77, "10S": 3.76, "20": 6.35, "30": 7.04,
              "40": 8.18, "60": 10.31, "80": 12.70, "100": 15.09,
              "120": 18.26, "140": 20.62, "160": 23.01, "XXS": 22.23},
    "10":    {"5S": 3.40, "10S": 4.19, "20": 6.35, "30": 7.80,
              "40": 9.27, "60": 12.70, "80": 15.09, "100": 18.26,
              "120": 21.44, "140": 25.40, "160": 28.58, "XXS": 25.40},
    "12":    {"5S": 3.96, "10S": 4.57, "20": 6.35, "30": 8.38,
              "STD": 9.53, "40": 10.31, "XS": 12.70, "60": 14.27,
              "80": 17.48, "100": 21.44, "120": 25.40, "140": 28.58,
              "160": 33.32, "XXS": 25.40},
    "14":    {"10": 6.35, "20": 7.92, "STD": 9.53, "30": 9.53,
              "40": 11.13, "XS": 12.70, "60": 15.09, "80": 19.05,
              "100": 23.83, "120": 27.79, "140": 31.75, "160": 35.71},
    "16":    {"10": 6.35, "20": 7.92, "STD": 9.53, "30": 9.53,
              "40": 12.70, "XS": 12.70, "60": 16.66, "80": 21.44,
              "100": 26.19, "120": 30.96, "140": 36.53, "160": 40.49},
    "18":    {"10": 6.35, "20": 7.92, "STD": 9.53, "30": 11.13,
              "XS": 12.70, "40": 14.27, "60": 19.05, "80": 23.83,
              "100": 29.36, "120": 34.93, "140": 39.67, "160": 45.24},
    "20":    {"10": 6.35, "20": 9.53, "STD": 9.53, "30": 12.70,
              "XS": 12.70, "40": 15.09, "60": 20.62, "80": 26.19,
              "100": 32.54, "120": 38.10, "140": 44.45, "160": 50.01},
    "22":    {"10": 6.35, "20": 9.53, "STD": 9.53, "30": 12.70,
              "XS": 12.70, "60": 22.23, "80": 28.58, "100": 34.93,
              "120": 41.28, "140": 47.63, "160": 53.98},
    "24":    {"10": 6.35, "20": 9.53, "STD": 9.53, "XS": 12.70,
              "30": 14.27, "40": 17.48, "60": 24.61, "80": 30.96,
              "100": 38.89, "120": 46.02, "140": 52.37, "160": 59.54},
    "26":    {"10": 7.92, "STD": 9.53, "20": 12.70, "XS": 12.70},
    "28":    {"10": 7.92, "STD": 9.53, "20": 12.70, "XS": 12.70,
              "30": 15.88},
    "30":    {"5S": 4.78, "10": 7.92, "STD": 9.53, "20": 12.70,
              "XS": 12.70, "30": 15.88},
    "32":    {"10": 7.92, "STD": 9.53, "20": 12.70, "XS": 12.70,
              "30": 15.88, "40": 17.48},
    "34":    {"10": 7.92, "STD": 9.53, "20": 12.70, "XS": 12.70,
              "30": 15.88, "40": 17.48},
    "36":    {"10": 7.92, "STD": 9.53, "20": 12.70, "XS": 12.70,
              "30": 15.88, "40": 19.05},
    "38":    {"STD": 9.53, "XS": 12.70, "20": 15.88, "30": 19.05},
    "40":    {"STD": 9.53, "XS": 12.70, "20": 15.88, "30": 19.05},
    "42":    {"STD": 9.53, "XS": 12.70, "20": 15.88, "30": 19.05},
    "44":    {"STD": 9.53, "XS": 12.70, "20": 15.88, "30": 19.05},
    "46":    {"STD": 9.53, "XS": 12.70, "20": 15.88, "30": 19.05},
    "48":    {"STD": 9.53, "XS": 12.70, "20": 15.88, "30": 19.05},
}


# --------------------------------------------------- alias STD / XS / 40S / 80S
# Untuk NPS <= 10: STD == Sch 40, XS == Sch 80.
# Untuk NPS >= 12: STD dan XS punya nilai tetap (sudah eksplisit di tabel).
# B36.19M: 40S == Sch 40 untuk NPS <= 10; 80S == Sch 80 untuk NPS <= 8.
def _install_aliases() -> None:
    small = NPS_ORDER[: NPS_ORDER.index("12")]          # 1/8 .. 10
    for nps in small:
        w = WALL_MM[nps]
        if "40" in w:
            w.setdefault("STD", w["40"])
            w.setdefault("40S", w["40"])
        if "80" in w:
            w.setdefault("XS", w["80"])
            w.setdefault("80S", w["80"])
    # NPS 10 dan 12 punya 40S/80S yang menyimpang dari Sch 40/80
    WALL_MM["10"]["80S"] = 12.70
    WALL_MM["12"]["40S"] = 9.53
    WALL_MM["12"]["80S"] = 12.70


_install_aliases()

# Urutan schedule dari tipis ke tebal, dipakai untuk sorting tampilan
SCHEDULE_ORDER = [
    "5S", "10S", "10", "20", "30", "STD", "40S", "40", "XS", "80S",
    "60", "80", "100", "120", "140", "160", "XXS",
]

STAINLESS_SCHEDULES = {"5S", "10S", "40S", "80S"}

# --------------------------------------------------- absolute roughness (mm)
# Sumber: Crane TP-410 App. A-23 / diagram Moody.
ROUGHNESS_MM: dict[str, float] = {
    "Commercial / carbon steel (new)": 0.045,
    "Carbon steel (light rust)": 0.15,
    "Carbon steel (moderate corrosion)": 0.50,
    "Stainless steel": 0.015,
    "Drawn tubing (copper, brass, alu)": 0.0015,
    "Cast iron (uncoated)": 0.26,
    "Cast iron (asphalt dipped)": 0.12,
    "Galvanized iron": 0.15,
    "Ductile iron (cement lined)": 0.10,
    "Concrete": 1.0,
    "PVC / HDPE / GRP (smooth plastic)": 0.0015,
    "Riveted steel": 3.0,
}
DEFAULT_ROUGHNESS_MM = 0.045


# ------------------------------------------------------------------ API
@dataclass(frozen=True)
class PipeSize:
    nps: str
    schedule: str
    od_mm: float
    wall_mm: float
    id_mm: float
    area_m2: float
    standard: str          # B36.19M untuk schedule "S", selain itu B36.10M

    @property
    def id_m(self) -> float:
        return self.id_mm / 1000.0

    @property
    def label(self) -> str:
        return '{}" Sch {}'.format(self.nps, self.schedule)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["label"] = self.label
        d["od_in"] = self.od_mm / 25.4
        d["id_in"] = self.id_mm / 25.4
        d["wall_in"] = self.wall_mm / 25.4
        return d


class PipeDataError(ValueError):
    pass


def get_pipe(nps: str, schedule: str) -> PipeSize:
    nps = str(nps).strip()
    schedule = str(schedule).strip().upper()
    if nps not in OD_MM:
        raise PipeDataError(
            "NPS {!r} tidak ada di ASME B36.10M. Pilihan: {}".format(nps, NPS_ORDER)
        )
    walls = WALL_MM.get(nps, {})
    if schedule not in walls:
        raise PipeDataError(
            'Schedule {!r} tidak tersedia untuk NPS {}". Yang ada: {}'.format(
                schedule, nps, available_schedules(nps)
            )
        )
    od = OD_MM[nps]
    t = walls[schedule]
    id_mm = od - 2.0 * t
    if id_mm <= 0:
        raise PipeDataError("ID non-fisik untuk {} Sch {}".format(nps, schedule))
    return PipeSize(
        nps=nps,
        schedule=schedule,
        od_mm=od,
        wall_mm=t,
        id_mm=id_mm,
        area_m2=math.pi * (id_mm / 1000.0) ** 2 / 4.0,
        standard="ASME B36.19M" if schedule in STAINLESS_SCHEDULES else "ASME B36.10M",
    )


def available_schedules(nps: str) -> list[str]:
    walls = WALL_MM.get(str(nps).strip(), {})
    return sorted(
        walls,
        key=lambda s: SCHEDULE_ORDER.index(s) if s in SCHEDULE_ORDER else 99,
    )


def candidate_sizes(schedule: str,
                    nps_min: str | None = None,
                    nps_max: str | None = None,
                    exclude_nps: list[str] | None = None) -> list[PipeSize]:
    """
    Daftar ukuran kandidat untuk auto-select, urut dari kecil ke besar.
    NPS yang tidak punya schedule tersebut dilewati (bukan error).
    """
    exclude = set(exclude_nps or [])
    lo = NPS_ORDER.index(nps_min) if nps_min in OD_MM else 0
    hi = NPS_ORDER.index(nps_max) if nps_max in OD_MM else len(NPS_ORDER) - 1
    out: list[PipeSize] = []
    for nps in NPS_ORDER[lo: hi + 1]:
        if nps in exclude:
            continue
        try:
            out.append(get_pipe(nps, schedule))
        except PipeDataError:
            continue
    return out


# NPS yang secara praktik industri jarang dipakai untuk piping proses
# (ada di standar, tapi jarang di-stock / fitting sulit didapat).
UNCOMMON_NPS = ["1/8", "1/4", "3/8", "1-1/4", "2-1/2", "3-1/2", "5",
                "22", "26", "28", "32", "34", "38", "44", "46"]
