"""
Unit conversion layer.

Semua perhitungan internal memakai SI base:
    length      m
    diameter    m
    area        m2
    vol flow    m3/s
    mass flow   kg/s
    velocity    m/s
    pressure    Pa (absolute kecuali dinyatakan lain)
    dP          Pa
    temperature K
    density     kg/m3
    viscosity   Pa.s
    roughness   m

Konversi hanya terjadi di boundary (input parsing / output formatting),
sehingga engine hidraulik tidak pernah melihat satuan non-SI.
"""
from __future__ import annotations

# ---------------------------------------------------------------- factors
# value_SI = value_user * FACTOR  (untuk unit yang murni skalar)
LENGTH = {
    "m": 1.0,
    "mm": 1e-3,
    "cm": 1e-2,
    "km": 1e3,
    "in": 0.0254,
    "ft": 0.3048,
    "mi": 1609.344,
}

VOL_FLOW = {
    "m3/s": 1.0,
    "m3/h": 1.0 / 3600.0,
    "m3/d": 1.0 / 86400.0,
    "L/s": 1e-3,
    "L/min": 1e-3 / 60.0,
    "L/h": 1e-3 / 3600.0,
    "gpm": 6.309019640e-5,          # US gallon per minute
    "gph": 6.309019640e-5 / 60.0,
    "bpd": 1.840130728e-6,          # barrel (42 US gal) per day
    "bph": 4.416313748e-5,
    "ft3/s": 0.0283168466,
    "ft3/h": 0.0283168466 / 3600.0,
}

# ------------------------------------------------- aliran kondisi standar
# Satuan ini menyatakan volume pada kondisi STANDAR, bukan kondisi operasi,
# sehingga konversinya ke laju massa membutuhkan densitas standar fluida -
# tidak bisa ditangani sebagai faktor skalar seperti tabel di atas.
#
#   unit -> (faktor volume ke m3, T standar [K], P standar [Pa])
#
# Nm3 memakai 0 C (konvensi Eropa), Sm3 memakai 15 C (ISO 13443),
# scf memakai 60 F dan 14.696 psia (konvensi Amerika).
STANDARD_VOL_FLOW: dict[str, tuple[float, float, float]] = {
    "Nm3/h":  (1.0 / 3600.0, 273.15, 101325.0),
    "Nm3/d":  (1.0 / 86400.0, 273.15, 101325.0),
    "Sm3/h":  (1.0 / 3600.0, 288.15, 101325.0),
    "Sm3/d":  (1.0 / 86400.0, 288.15, 101325.0),
    "scfm":   (0.0283168466 / 60.0, 288.7056, 101325.0),
    "scfh":   (0.0283168466 / 3600.0, 288.7056, 101325.0),
    "MMscfd": (1e6 * 0.0283168466 / 86400.0, 288.7056, 101325.0),
    "MSCFD":  (1e3 * 0.0283168466 / 86400.0, 288.7056, 101325.0),
}

MASS_FLOW = {
    "kg/s": 1.0,
    "kg/h": 1.0 / 3600.0,
    "t/h": 1000.0 / 3600.0,
    "lb/s": 0.45359237,
    "lb/h": 0.45359237 / 3600.0,
}

# Tekanan: butuh offset untuk gauge -> absolute
PRESSURE = {
    "Pa":    (1.0, 0.0),
    "kPa":   (1e3, 0.0),
    "MPa":   (1e6, 0.0),
    "bar":   (1e5, 0.0),
    "bara":  (1e5, 0.0),
    "barg":  (1e5, 101325.0),
    "psi":   (6894.757293, 0.0),
    "psia":  (6894.757293, 0.0),
    "psig":  (6894.757293, 101325.0),
    "kg/cm2":(98066.5, 0.0),
    "atm":   (101325.0, 0.0),
    "mmH2O": (9.80665, 0.0),
    "inH2O": (249.0889, 0.0),
}

# Pressure DIFFERENCE / drop: selalu murni skalar, tidak ada offset gauge
DP = {
    "Pa": 1.0,
    "kPa": 1e3,
    "MPa": 1e6,
    "bar": 1e5,
    "psi": 6894.757293,
    "kg/cm2": 98066.5,
    "mmH2O": 9.80665,
    "inH2O": 249.0889,
}

# Tegangan / allowable stress. Disimpan sebagai Pa agar seragam, tetapi
# perhitungan B31.3 memakai MPa (1 MPa = 1 N/mm2).
STRESS = {
    "MPa": 1e6,
    "N/mm2": 1e6,
    "kPa": 1e3,
    "bar": 1e5,
    "psi": 6894.757293,
    "ksi": 6.894757293e6,
    "kg/cm2": 98066.5,
}

VELOCITY = {
    "m/s": 1.0,
    "ft/s": 0.3048,
    "ft/min": 0.3048 / 60.0,
    "km/h": 1000.0 / 3600.0,
}

DENSITY = {
    "kg/m3": 1.0,
    "g/cm3": 1000.0,
    "lb/ft3": 16.0184634,
    "lb/gal": 119.826427,
}

VISCOSITY_DYNAMIC = {
    "Pa.s": 1.0,
    "cP": 1e-3,
    "mPa.s": 1e-3,
    "P": 0.1,
    "lb/ft.s": 1.48816394,
}

VISCOSITY_KINEMATIC = {
    "m2/s": 1.0,
    "cSt": 1e-6,
    "mm2/s": 1e-6,
    "St": 1e-4,
    "ft2/s": 0.09290304,
}

# ---------------------------------------------------------------- helpers

class UnitError(ValueError):
    pass


def _scalar(value: float, unit: str, table: dict, kind: str) -> float:
    try:
        f = table[unit]
    except KeyError:
        raise UnitError(f"Satuan {kind} tidak dikenal: {unit!r}. Pilihan: {sorted(table)}")
    if f is None:
        raise UnitError(f"Satuan {unit!r} butuh penanganan khusus (kondisi standar).")
    return value * f


def to_si_length(v: float, u: str) -> float:
    return _scalar(v, u, LENGTH, "panjang")


def from_si_length(v: float, u: str) -> float:
    return v / LENGTH[u]


def to_si_vol_flow(v: float, u: str) -> float:
    return _scalar(v, u, VOL_FLOW, "flow volumetrik")


def from_si_vol_flow(v: float, u: str) -> float:
    return v / VOL_FLOW[u]


def to_si_mass_flow(v: float, u: str) -> float:
    return _scalar(v, u, MASS_FLOW, "flow massa")


def from_si_mass_flow(v: float, u: str) -> float:
    return v / MASS_FLOW[u]


def to_si_pressure(v: float, u: str) -> float:
    """Kembalikan tekanan ABSOLUT dalam Pa."""
    try:
        f, off = PRESSURE[u]
    except KeyError:
        raise UnitError(f"Satuan tekanan tidak dikenal: {u!r}. Pilihan: {sorted(PRESSURE)}")
    return v * f + off


def from_si_pressure(v: float, u: str) -> float:
    f, off = PRESSURE[u]
    return (v - off) / f


def to_si_dp(v: float, u: str) -> float:
    return _scalar(v, u, DP, "beda tekanan")


def from_si_dp(v: float, u: str) -> float:
    return v / DP[u]


def is_standard_flow(unit: str) -> bool:
    return unit in STANDARD_VOL_FLOW


def standard_density(unit: str, molar_mass_kg_per_mol: float) -> float:
    """
    Densitas pada kondisi standar satuan tersebut, memakai gas ideal:

        rho_std = P_std * M / (R * T_std)

    Gas ideal adalah konvensi yang lazim untuk mendefinisikan Nm3 dan scf;
    pada 0-15 C dan 1 atm, penyimpangan gas nyata di bawah ~0.3% untuk
    gas proses pada umumnya.
    """
    if unit not in STANDARD_VOL_FLOW:
        raise UnitError(f"Satuan {unit!r} bukan satuan kondisi standar.")
    if molar_mass_kg_per_mol is None or molar_mass_kg_per_mol <= 0:
        raise UnitError(
            f"Satuan {unit!r} menyatakan volume pada kondisi standar, "
            "sehingga membutuhkan massa molar fluida untuk diubah menjadi "
            "laju massa. Isi massa molar, atau pakai satuan pada kondisi "
            "operasi (mis. m3/h) / satuan massa (kg/h)."
        )
    _, t_std, p_std = STANDARD_VOL_FLOW[unit]
    return p_std * molar_mass_kg_per_mol / (8.314462618 * t_std)


def to_si_standard_flow(value: float, unit: str,
                        molar_mass_kg_per_mol: float) -> float:
    """Laju volumetrik standar -> laju MASSA dalam kg/s."""
    factor, _, _ = STANDARD_VOL_FLOW[unit]
    return value * factor * standard_density(unit, molar_mass_kg_per_mol)


def to_si_gauge_pressure(v: float, u: str) -> float:
    """
    Kembalikan tekanan GAUGE dalam Pa.

    ASME B31.3 para. 304.1.2 memakai internal design GAUGE pressure,
    bukan absolut - keliru di sini membuat ketebalan salah sekitar
    1 bar, yang signifikan untuk line bertekanan rendah.
    """
    try:
        f, off = PRESSURE[u]
    except KeyError:
        raise UnitError(f"Satuan tekanan tidak dikenal: {u!r}. Pilihan: {sorted(PRESSURE)}")
    # to_si_pressure menghasilkan absolut; gauge = absolut - 1 atm
    return v * f + off - 101325.0


def from_si_gauge_pressure(v: float, u: str) -> float:
    f, off = PRESSURE[u]
    return (v + 101325.0 - off) / f


def to_si_stress(v: float, u: str) -> float:
    return _scalar(v, u, STRESS, "tegangan")


def from_si_stress(v: float, u: str) -> float:
    return v / STRESS[u]


def to_si_velocity(v: float, u: str) -> float:
    return _scalar(v, u, VELOCITY, "kecepatan")


def from_si_velocity(v: float, u: str) -> float:
    return v / VELOCITY[u]


def to_si_density(v: float, u: str) -> float:
    return _scalar(v, u, DENSITY, "densitas")


def from_si_density(v: float, u: str) -> float:
    return v / DENSITY[u]


def to_si_viscosity(v: float, u: str) -> float:
    """Dynamic viscosity -> Pa.s."""
    return _scalar(v, u, VISCOSITY_DYNAMIC, "viskositas dinamik")


def from_si_viscosity(v: float, u: str) -> float:
    return v / VISCOSITY_DYNAMIC[u]


def to_si_temperature(v: float, u: str) -> float:
    u = u.strip().upper().replace("DEG", "").replace("°", "").strip()
    if u in ("K",):
        return v
    if u in ("C",):
        return v + 273.15
    if u in ("F",):
        return (v - 32.0) * 5.0 / 9.0 + 273.15
    if u in ("R",):
        return v * 5.0 / 9.0
    raise UnitError(f"Satuan suhu tidak dikenal: {u!r}. Pilihan: K, C, F, R")


def from_si_temperature(v: float, u: str) -> float:
    u = u.strip().upper().replace("DEG", "").replace("°", "").strip()
    if u == "K":
        return v
    if u == "C":
        return v - 273.15
    if u == "F":
        return (v - 273.15) * 9.0 / 5.0 + 32.0
    if u == "R":
        return v * 9.0 / 5.0
    raise UnitError(f"Satuan suhu tidak dikenal: {u!r}")


# ---------------------------------------------------------------- presets
# Set satuan default untuk masing-masing sistem, dipakai frontend.
UNIT_SETS = {
    "SI": {
        "length": "m", "diameter": "mm", "vol_flow": "m3/h", "mass_flow": "kg/h",
        "pressure": "barg", "dp": "bar", "dp_per_length": "bar/100m",
        "velocity": "m/s", "density": "kg/m3", "viscosity": "cP",
        "temperature": "C", "roughness": "mm",
        "stress": "MPa", "wall": "mm",
    },
    "US": {
        "length": "ft", "diameter": "in", "vol_flow": "gpm", "mass_flow": "lb/h",
        "pressure": "psig", "dp": "psi", "dp_per_length": "psi/100ft",
        "velocity": "ft/s", "density": "lb/ft3", "viscosity": "cP",
        "temperature": "F", "roughness": "in",
        "stress": "psi", "wall": "in",
    },
}


def dp_per_length_si(value: float, unit: str) -> float:
    """Konversi gradien tekanan ke Pa/m."""
    if unit == "Pa/m":
        return value
    if unit == "bar/100m":
        return value * 1e5 / 100.0
    if unit == "kPa/100m":
        return value * 1e3 / 100.0
    if unit == "psi/100ft":
        return value * 6894.757293 / (100.0 * 0.3048)
    if unit == "psi/ft":
        return value * 6894.757293 / 0.3048
    raise UnitError(f"Satuan gradien tekanan tidak dikenal: {unit!r}")


def dp_per_length_from_si(value: float, unit: str) -> float:
    if unit == "Pa/m":
        return value
    if unit == "bar/100m":
        return value * 100.0 / 1e5
    if unit == "kPa/100m":
        return value * 100.0 / 1e3
    if unit == "psi/100ft":
        return value * (100.0 * 0.3048) / 6894.757293
    if unit == "psi/ft":
        return value * 0.3048 / 6894.757293
    raise UnitError(f"Satuan gradien tekanan tidak dikenal: {unit!r}")
