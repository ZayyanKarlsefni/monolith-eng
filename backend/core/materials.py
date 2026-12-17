"""
Database material dan koefisien untuk ASME B31.3.

Berisi:
  - loader tabel allowable stress (data/allowable_stress.json, dapat diedit)
  - interpolasi S terhadap suhu
  - koefisien Y, Table 304.1.1
  - quality factor E (Table A-1A / A-1B) dan weld joint strength
    reduction factor W (para. 302.3.5(e))

Status data:
    Setiap material membawa field `status`. Nilai "indicative" berarti
    angkanya BELUM diverifikasi terhadap edisi B31.3 yang berlaku di
    proyek. Modul ini meneruskan status tersebut ke hasil perhitungan,
    sehingga UI dan laporan dapat menandainya dengan jelas.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass, asdict
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "allowable_stress.json"

_lock = threading.Lock()
_cache: dict | None = None
_cache_mtime: float | None = None


class MaterialError(ValueError):
    pass


# --------------------------------------------------- koefisien Y (304.1.1)
# Berlaku untuk t < D/6. Di luar itu Y dihitung dari geometri, lihat
# y_coefficient().
_Y_TEMP_C = [482.0, 510.0, 538.0, 566.0, 593.0, 621.0]
_Y_TABLE: dict[str, list[float]] = {
    "ferritic":       [0.4, 0.5, 0.7, 0.7, 0.7, 0.7],
    "austenitic":     [0.4, 0.4, 0.4, 0.4, 0.5, 0.7],
    "other_ductile":  [0.4, 0.4, 0.4, 0.4, 0.4, 0.4],
    "nickel_special": [0.4, 0.4, 0.4, 0.4, 0.4, 0.4],
    "cast_iron":      [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
}
Y_CLASSES = {
    "ferritic": "Baja feritik (carbon steel, low alloy, ferritic/martensitic stainless)",
    "austenitic": "Baja austenitik (304/316/321/347, duplex)",
    "other_ductile": "Logam ulet lain (nikel, tembaga, aluminium, titanium)",
    "nickel_special": "Nickel alloy UNS N06690 / N06600 / N06025",
    "cast_iron": "Besi tuang (getas)",
}


def _interp(x: float, xs: list[float], ys: list[float]) -> float:
    """Interpolasi linear; di luar rentang dijepit ke nilai ujung."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            x0, x1 = xs[i - 1], xs[i]
            y0, y1 = ys[i - 1], ys[i]
            if x1 == x0:
                return y1
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return ys[-1]


def y_coefficient(y_class: str,
                  temperature_c: float,
                  od_mm: float | None = None,
                  t_mm: float | None = None,
                  d_inner_mm: float | None = None,
                  c_mm: float = 0.0) -> tuple[float, str]:
    """
    Koefisien Y, ASME B31.3 Table 304.1.1.

    Untuk t >= D/6, Table 304.1.1 tidak berlaku dan B31.3 memberi:
        Y = (d + 2c) / (D + d + 2c)

    Return (Y, basis).
    """
    cls = (y_class or "ferritic").strip().lower()
    if cls not in _Y_TABLE:
        raise MaterialError(
            "Kelas Y {!r} tidak dikenal. Pilihan: {}".format(
                y_class, sorted(_Y_TABLE))
        )

    if (od_mm is not None and t_mm is not None and t_mm >= od_mm / 6.0):
        d = d_inner_mm if d_inner_mm is not None else (od_mm - 2.0 * t_mm)
        y = (d + 2.0 * c_mm) / (od_mm + d + 2.0 * c_mm)
        return y, "dinding tebal (t >= D/6): Y = (d+2c)/(D+d+2c)"

    y = _interp(temperature_c, _Y_TEMP_C, _Y_TABLE[cls])
    return y, "Table 304.1.1, kelas {}, {:.0f} C".format(cls, temperature_c)


# ------------------------------------------------------------ quality factor
# Table A-1B - weld joint quality factor Ej untuk bentuk produk umum.
WELD_QUALITY_FACTORS: dict[str, dict] = {
    "seamless": {"E": 1.00, "label": "Seamless (tanpa las memanjang)"},
    "erw": {"E": 0.85, "label": "Electric resistance welded (ERW)"},
    "efw_dbl_100rt": {"E": 1.00,
                      "label": "Electric fusion welded, double butt, 100% radiography"},
    "efw_dbl_spot": {"E": 0.90,
                     "label": "Electric fusion welded, double butt, spot radiography"},
    "efw_dbl_none": {"E": 0.85,
                     "label": "Electric fusion welded, double butt, tanpa radiography"},
    "efw_sgl_100rt": {"E": 0.90,
                      "label": "Electric fusion welded, single butt, 100% radiography"},
    "efw_sgl_none": {"E": 0.80,
                     "label": "Electric fusion welded, single butt, tanpa radiography"},
    "furnace_butt": {"E": 0.60, "label": "Furnace butt welded / continuous welded"},
}


def weld_quality_factor(key: str) -> tuple[float, str]:
    d = WELD_QUALITY_FACTORS.get((key or "seamless").strip().lower())
    if d is None:
        raise MaterialError(
            "Quality factor {!r} tidak dikenal. Pilihan: {}".format(
                key, sorted(WELD_QUALITY_FACTORS))
        )
    return d["E"], d["label"]


def weld_strength_reduction_factor(temperature_c: float,
                                   has_longitudinal_weld: bool) -> tuple[float, str]:
    """
    Weld joint strength reduction factor W, para. 302.3.5(e).

    W = 1.0 di bawah rentang creep. Di atas itu W menurun untuk sambungan
    las memanjang. Nilai tepatnya bergantung material dan ada di Table
    302.3.5 - implementasi ini memakai pendekatan konservatif dan
    memberi peringatan agar user memeriksa tabelnya sendiri.
    """
    if not has_longitudinal_weld:
        return 1.0, "W = 1.0 (pipa seamless, tidak ada las memanjang)"
    if temperature_c <= 510.0:
        return 1.0, "W = 1.0 (di bawah rentang creep, para. 302.3.5(e))"
    # Pendekatan konservatif linear 1.0 di 510 C sampai 0.5 di 815 C
    w = max(0.5, 1.0 - 0.5 * (temperature_c - 510.0) / (815.0 - 510.0))
    return w, ("W = {:.3f} (PERKIRAAN konservatif untuk las memanjang di "
               "rentang creep - WAJIB dicek terhadap Table 302.3.5 untuk "
               "material Anda)".format(w))


# ------------------------------------------------------------- material DB
@dataclass
class MaterialStress:
    material_id: str
    label: str
    stress_mpa: float
    temperature_c: float
    y_class: str
    e_default: float
    status: str                 # "indicative" | "verified" | "manual"
    edition: str | None
    min_temp_c: float | None
    max_temp_c: float | None
    source: str
    warnings: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def _load() -> dict:
    global _cache, _cache_mtime
    with _lock:
        if not DATA_FILE.is_file():
            raise MaterialError(
                "File data allowable stress tidak ditemukan di {}. "
                "Masukkan nilai S secara manual, atau kembalikan file "
                "tersebut.".format(DATA_FILE)
            )
        mtime = DATA_FILE.stat().st_mtime
        if _cache is None or _cache_mtime != mtime:
            try:
                _cache = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise MaterialError(
                    "File {} bukan JSON yang valid: {}".format(DATA_FILE.name, exc)
                ) from exc
            _cache_mtime = mtime
        return _cache


def list_materials() -> list[dict]:
    """Ringkasan material untuk dropdown frontend."""
    out = []
    for m in _load().get("materials", []):
        temps = m.get("temp_c") or [0.0]
        out.append({
            "id": m["id"],
            "label": "{} {} - {}".format(m.get("spec", ""), m.get("grade", ""),
                                         m.get("form", "")).strip(" -"),
            "spec": m.get("spec"),
            "grade": m.get("grade"),
            "family": m.get("family"),
            "form": m.get("form"),
            "y_class": m.get("y_class", "ferritic"),
            "e_default": m.get("e_default", 1.0),
            "min_temp_c": m.get("min_temp_c"),
            "max_temp_c": max(temps),
            "status": m.get("status", "indicative"),
            "edition": m.get("edition"),
        })
    return out


def get_material(material_id: str) -> dict:
    for m in _load().get("materials", []):
        if m["id"] == material_id:
            return m
    raise MaterialError(
        "Material {!r} tidak ada di database. Lihat /api/materials, atau "
        "masukkan S secara manual.".format(material_id)
    )


def allowable_stress(material_id: str, temperature_c: float) -> MaterialStress:
    """
    Basic allowable stress S pada suhu desain, hasil interpolasi linear
    antar titik tabel (praktik yang diizinkan B31.3).
    """
    m = get_material(material_id)
    temps = m.get("temp_c") or []
    stresses = m.get("stress_mpa") or []
    if len(temps) != len(stresses) or not temps:
        raise MaterialError(
            "Data suhu/stress material {!r} tidak konsisten.".format(material_id)
        )

    warnings: list[str] = []
    t_min, t_max = min(temps), max(temps)

    if temperature_c > t_max:
        raise MaterialError(
            "Suhu desain {:.0f} C melebihi batas tabel material {} "
            "({:.0f} C). B31.3 tidak memberi allowable stress di atas "
            "batas itu - pilih material lain atau turunkan suhu desain.".format(
                temperature_c, material_id, t_max)
        )

    lo_limit = m.get("min_temp_c")
    if lo_limit is not None and temperature_c < lo_limit:
        warnings.append(
            "Suhu desain {:.0f} C di bawah batas suhu rendah material "
            "({:.0f} C). Butuh impact test dan/atau material lain - lihat "
            "B31.3 para. 323.2.2 dan Table 323.2.2.".format(
                temperature_c, lo_limit)
        )
    if temperature_c < t_min:
        warnings.append(
            "Suhu desain di bawah titik tabel terendah; S diambil dari nilai "
            "suhu terendah yang tersedia ({:.0f} C).".format(t_min)
        )

    status = m.get("status", "indicative")
    if status != "verified":
        warnings.append(
            "Allowable stress material ini berstatus '{}': BELUM diverifikasi "
            "terhadap edisi ASME B31.3 proyek Anda. Cocokkan dengan Table A-1 "
            "sebelum dipakai untuk desain, atau masukkan S secara "
            "manual.".format(status)
        )

    s = _interp(temperature_c, temps, stresses)
    label = "{} {}".format(m.get("spec", ""), m.get("grade", "")).strip()

    return MaterialStress(
        material_id=material_id,
        label=label,
        stress_mpa=s,
        temperature_c=temperature_c,
        y_class=m.get("y_class", "ferritic"),
        e_default=m.get("e_default", 1.0),
        status=status,
        edition=m.get("edition"),
        min_temp_c=lo_limit,
        max_temp_c=t_max,
        source="data/allowable_stress.json (interpolasi linear)",
        warnings=warnings,
    )


def manual_stress(stress_mpa: float,
                  temperature_c: float,
                  y_class: str = "ferritic",
                  label: str = "Custom material") -> MaterialStress:
    if stress_mpa <= 0:
        raise MaterialError("Allowable stress harus > 0.")
    return MaterialStress(
        material_id="manual",
        label=label,
        stress_mpa=stress_mpa,
        temperature_c=temperature_c,
        y_class=y_class,
        e_default=1.0,
        status="manual",
        edition=None,
        min_temp_c=None,
        max_temp_c=None,
        source="input manual user",
        warnings=[],
    )
