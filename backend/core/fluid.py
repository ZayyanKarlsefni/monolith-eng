"""
Layer properti fluida.

Dua sumber:
  1. CoolProp (default) - hitung densitas, viskositas, kecepatan suara, dsb
     dari tekanan & suhu. Untuk air/steam CoolProp memakai IAPWS-95
     (referensi yang mendasari IAPWS-IF97), jadi steam sudah tercakup.
  2. Manual override - user mengetik sendiri densitas & viskositas.
     Wajib untuk crude oil, slurry, larutan proses, dan campuran yang
     tidak ada di library.

Semua nilai keluar dalam SI: Pa, K, kg/m3, Pa.s, m/s.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

try:
    from CoolProp.CoolProp import PropsSI, PhaseSI
    COOLPROP_AVAILABLE = True
except Exception:                                    # pragma: no cover
    COOLPROP_AVAILABLE = False


class FluidError(ValueError):
    pass


# --------------------------------------------------------------- katalog
# label tampilan -> nama CoolProp
FLUID_CATALOG: dict[str, str] = {
    # Air & steam
    "Water / Steam": "Water",
    # Gas ringan & utilitas
    "Air": "Air",
    "Nitrogen": "Nitrogen",
    "Oxygen": "Oxygen",
    "Hydrogen": "Hydrogen",
    "Carbon dioxide": "CarbonDioxide",
    "Carbon monoxide": "CarbonMonoxide",
    "Hydrogen sulfide": "HydrogenSulfide",
    "Ammonia": "Ammonia",
    "Argon": "Argon",
    "Helium": "Helium",
    # Hidrokarbon
    "Methane": "Methane",
    "Ethane": "Ethane",
    "Propane": "n-Propane",
    "n-Butane": "n-Butane",
    "iso-Butane": "IsoButane",
    "n-Pentane": "n-Pentane",
    "n-Hexane": "n-Hexane",
    "n-Heptane": "n-Heptane",
    "n-Octane": "n-Octane",
    "Ethylene": "Ethylene",
    "Propylene": "Propylene",
    "Benzene": "Benzene",
    "Toluene": "Toluene",
    "Cyclohexane": "CycloHexane",
    # Oksigenat & refrigeran umum
    "Methanol": "Methanol",
    "Ethanol": "Ethanol",
    "Acetone": "Acetone",
    "R134a": "R134a",
    "R410A": "R410A",
    "R717 (Ammonia)": "Ammonia",
    "Ethylene glycol (MEG)": "MEG",
    # Fluida termal
    "Dowtherm A / therminol (perkiraan)": "INCOMP::DowQ",
}

PHASE_LABEL = {
    "liquid": "liquid",
    "supercritical_liquid": "liquid (supercritical)",
    "supercritical": "supercritical",
    "supercritical_gas": "gas (supercritical)",
    "gas": "gas",
    "twophase": "two-phase",
    "unknown": "unknown",
    "not_imposed": "unknown",
}


@dataclass
class FluidProps:
    """Properti satu fasa pada kondisi P, T tertentu (semua SI)."""
    name: str
    source: str                     # "CoolProp" | "manual" | "CoolProp + override"
    pressure_pa: float
    temperature_k: float
    density: float                  # kg/m3
    viscosity: float                # Pa.s  (dynamic)
    phase: str = "unknown"
    molar_mass: float | None = None         # kg/mol
    speed_of_sound: float | None = None     # m/s
    vapor_pressure_pa: float | None = None  # Pa (untuk cek kavitasi)
    cp: float | None = None                 # J/kg-K
    cv: float | None = None                 # J/kg-K
    z_factor: float | None = None
    compressible: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def kinematic_viscosity(self) -> float:
        return self.viscosity / self.density

    @property
    def gamma(self) -> float | None:
        """Rasio panas jenis cp/cv (k), untuk perhitungan compressible."""
        if self.cp and self.cv and self.cv > 0:
            return self.cp / self.cv
        return None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kinematic_viscosity_cSt"] = self.kinematic_viscosity * 1e6
        d["viscosity_cP"] = self.viscosity * 1e3
        d["gamma"] = self.gamma
        return d


# ------------------------------------------------------------ CoolProp calls
def _props(key: str, fluid: str, p: float, t: float) -> float | None:
    try:
        v = PropsSI(key, "P", p, "T", t, fluid)
        if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
            return None
        return float(v)
    except Exception:
        return None


def from_coolprop(fluid_label: str,
                  pressure_pa: float,
                  temperature_k: float) -> FluidProps:
    if not COOLPROP_AVAILABLE:
        raise FluidError(
            "CoolProp tidak terpasang. Jalankan: pip install CoolProp, "
            "atau pakai mode input properti manual."
        )
    cp_name = FLUID_CATALOG.get(fluid_label, fluid_label)
    warnings: list[str] = []

    rho = _props("D", cp_name, pressure_pa, temperature_k)
    if rho is None:
        raise FluidError(
            "CoolProp gagal menghitung {} pada {:.4g} bar-a / {:.4g} K. "
            "Kondisi mungkin di luar rentang, tepat di garis saturasi, atau "
            "di dalam dome dua-fasa. Untuk kondisi saturasi pakai mode "
            "two-phase, atau masukkan properti secara manual.".format(
                fluid_label, pressure_pa / 1e5, temperature_k
            )
        )
    mu = _props("V", cp_name, pressure_pa, temperature_k)
    if mu is None or mu <= 0:
        raise FluidError(
            "Viskositas {} tidak tersedia di CoolProp pada kondisi ini. "
            "Masukkan viskositas secara manual.".format(fluid_label)
        )

    try:
        phase_raw = PhaseSI("P", pressure_pa, "T", temperature_k, cp_name)
    except Exception:
        phase_raw = "unknown"
    phase = PHASE_LABEL.get(phase_raw, phase_raw)

    mm = _props("M", cp_name, pressure_pa, temperature_k)
    sos = _props("A", cp_name, pressure_pa, temperature_k)
    cpv = _props("C", cp_name, pressure_pa, temperature_k)
    cvv = _props("O", cp_name, pressure_pa, temperature_k)
    z = _props("Z", cp_name, pressure_pa, temperature_k)

    # Tekanan uap: hanya bermakna di bawah suhu kritis
    pvap = None
    try:
        tcrit = PropsSI("Tcrit", cp_name)
        if temperature_k < tcrit:
            pvap = float(PropsSI("P", "T", temperature_k, "Q", 0, cp_name))
    except Exception:
        pvap = None

    compressible = "gas" in phase or "supercritical" in phase

    if phase == "two-phase":
        warnings.append(
            "Kondisi berada di dalam dome dua-fasa. Properti satu-fasa tidak "
            "berlaku - gunakan mode two-phase."
        )
    if pvap is not None and not compressible and pressure_pa < pvap * 1.05:
        warnings.append(
            "Tekanan operasi hanya {:.1f}% di atas tekanan uap "
            "({:.4g} bar-a). Risiko flashing / kavitasi.".format(
                pressure_pa / pvap * 100.0, pvap / 1e5
            )
        )

    return FluidProps(
        name=fluid_label,
        source="CoolProp",
        pressure_pa=pressure_pa,
        temperature_k=temperature_k,
        density=rho,
        viscosity=mu,
        phase=phase,
        molar_mass=mm,
        speed_of_sound=sos,
        vapor_pressure_pa=pvap,
        cp=cpv,
        cv=cvv,
        z_factor=z,
        compressible=compressible,
        warnings=warnings,
    )


def from_manual(name: str,
                density: float,
                viscosity: float,
                pressure_pa: float = 101325.0,
                temperature_k: float = 288.15,
                compressible: bool = False,
                molar_mass: float | None = None,
                gamma: float | None = None,
                vapor_pressure_pa: float | None = None,
                speed_of_sound: float | None = None) -> FluidProps:
    if density <= 0:
        raise FluidError("Densitas harus > 0.")
    if viscosity <= 0:
        raise FluidError("Viskositas harus > 0.")

    cp_val = cv_val = None
    if gamma and gamma > 1.0:
        # Simpan gamma lewat pasangan cp/cv dummy agar properti .gamma bekerja
        cv_val = 1000.0
        cp_val = 1000.0 * gamma

    sos = speed_of_sound
    if compressible and sos is None and molar_mass and gamma:
        R = 8.314462618
        sos = math.sqrt(gamma * R * temperature_k / molar_mass)

    return FluidProps(
        name=name or "Custom fluid",
        source="manual",
        pressure_pa=pressure_pa,
        temperature_k=temperature_k,
        density=density,
        viscosity=viscosity,
        phase="gas" if compressible else "liquid",
        molar_mass=molar_mass,
        speed_of_sound=sos,
        vapor_pressure_pa=vapor_pressure_pa,
        cp=cp_val,
        cv=cv_val,
        compressible=compressible,
    )


def saturated_phases(fluid_label: str,
                     pressure_pa: float) -> tuple[FluidProps, FluidProps, float]:
    """
    Properti fasa cair dan uap pada garis saturasi untuk tekanan tertentu.
    Dipakai mode two-phase saat user memberi tekanan + kualitas uap.

    Return: (props_liquid, props_vapour, T_sat)
    """
    if not COOLPROP_AVAILABLE:
        raise FluidError("CoolProp diperlukan untuk perhitungan saturasi.")
    cp_name = FLUID_CATALOG.get(fluid_label, fluid_label)
    try:
        tsat = float(PropsSI("T", "P", pressure_pa, "Q", 0, cp_name))
    except Exception as exc:
        raise FluidError(
            "Gagal mendapatkan kondisi saturasi {} pada {:.4g} bar-a: {}".format(
                fluid_label, pressure_pa / 1e5, exc
            )
        )

    def _at(q: int) -> FluidProps:
        rho = float(PropsSI("D", "P", pressure_pa, "Q", q, cp_name))
        mu = float(PropsSI("V", "P", pressure_pa, "Q", q, cp_name))
        try:
            sos = float(PropsSI("A", "P", pressure_pa, "Q", q, cp_name))
        except Exception:
            sos = None
        return FluidProps(
            name="{} ({})".format(fluid_label, "liquid" if q == 0 else "vapour"),
            source="CoolProp",
            pressure_pa=pressure_pa,
            temperature_k=tsat,
            density=rho,
            viscosity=mu,
            phase="liquid" if q == 0 else "gas",
            speed_of_sound=sos,
            vapor_pressure_pa=pressure_pa,
            compressible=(q == 1),
        )

    return _at(0), _at(1), tsat


def from_coolprop_saturated(fluid_label: str,
                            pressure_pa: float,
                            quality: int = 1) -> FluidProps:
    """
    Properti LENGKAP pada garis saturasi, untuk satu fasa saja.

    Diperlukan karena PropsSI dengan pasangan (P, T) gagal tepat di garis
    saturasi - keadaan yang justru lazim pada relief kebakaran, di mana
    uap yang dilepas adalah uap jenuh pada tekanan relieving.

    quality = 1 untuk uap jenuh, 0 untuk cairan jenuh.
    """
    if not COOLPROP_AVAILABLE:
        raise FluidError("CoolProp diperlukan untuk properti saturasi.")
    cp_name = FLUID_CATALOG.get(fluid_label, fluid_label)

    def _q(key: str) -> float | None:
        try:
            v = PropsSI(key, "P", pressure_pa, "Q", quality, cp_name)
            if v is None or math.isnan(v) or math.isinf(v):
                return None
            return float(v)
        except Exception:
            return None

    rho = _q("D")
    mu = _q("V")
    t_sat = _q("T")
    if rho is None or mu is None or t_sat is None:
        raise FluidError(
            "Properti saturasi {} pada {:.4g} bar-a tidak tersedia di "
            "CoolProp. Masukkan properti secara manual.".format(
                fluid_label, pressure_pa / 1e5))

    cp_v, cv_v = _q("C"), _q("O")
    warnings: list[str] = []
    if quality == 1:
        warnings.append(
            "Properti diambil pada UAP JENUH di tekanan relieving "
            "({:.2f} C). Uap jenuh berada tepat di garis saturasi - "
            "sedikit pendinginan akan menghasilkan kondensat.".format(
                t_sat - 273.15))

    return FluidProps(
        name="{} ({})".format(fluid_label,
                              "uap jenuh" if quality == 1 else "cairan jenuh"),
        source="CoolProp (garis saturasi)",
        pressure_pa=pressure_pa,
        temperature_k=t_sat,
        density=rho,
        viscosity=mu,
        phase="gas" if quality == 1 else "liquid",
        molar_mass=_q("M"),
        speed_of_sound=_q("A"),
        vapor_pressure_pa=pressure_pa,
        cp=cp_v,
        cv=cv_v,
        z_factor=_q("Z"),
        compressible=(quality == 1),
        warnings=warnings,
    )


def list_fluids() -> list[str]:
    return list(FLUID_CATALOG.keys())


@dataclass
class AirProps:
    """Properti udara kering pada 1 atm untuk perhitungan film permukaan."""
    temperature_c: float
    density: float               # kg/m3
    viscosity: float             # Pa.s
    kinematic_viscosity: float   # m2/s
    conductivity: float          # W/m.K
    prandtl: float

    def to_dict(self) -> dict:
        return asdict(self)


def air_properties(temperature_c: float,
                   pressure_pa: float = 101325.0) -> AirProps:
    """
    Properti udara dari CoolProp - dipakai modul insulasi untuk koefisien
    film permukaan. Diambil dari CoolProp, bukan dari fit polinomial
    hardcoded, supaya nilainya dapat ditelusuri dan konsisten dengan
    properti fluida lain di toolkit ini.
    """
    if not COOLPROP_AVAILABLE:
        raise FluidError(
            "CoolProp tidak tersedia - properti udara untuk perhitungan "
            "insulasi tidak dapat dihitung.")
    t_k = temperature_c + 273.15
    if t_k <= 0:
        raise FluidError("Suhu udara harus di atas nol absolut.")
    try:
        rho = PropsSI("D", "T", t_k, "P", pressure_pa, "Air")
        mu = PropsSI("V", "T", t_k, "P", pressure_pa, "Air")
        k = PropsSI("L", "T", t_k, "P", pressure_pa, "Air")
        pr = PropsSI("PRANDTL", "T", t_k, "P", pressure_pa, "Air")
    except Exception as exc:
        raise FluidError(
            "Properti udara pada {:.1f} C gagal dihitung: {}".format(
                temperature_c, exc)) from exc
    return AirProps(temperature_c=temperature_c, density=rho, viscosity=mu,
                    kinematic_viscosity=mu / rho, conductivity=k, prandtl=pr)
