"""
Engine hidraulik satu-fasa.

Liquid (incompressible)
    Darcy-Weisbach dengan friction factor Colebrook-White.
    dP = f*(L/D)*rho*v^2/2 + sum(K)*rho*v^2/2 + rho*g*dz

Gas / vapour (compressible)
    Persamaan aliran isotermal:
        P1^2 - P2^2 = G^2 * Rs * T * [ f*L/D + sum(K) + 2*ln(P1/P2) ]
    G = mass flux konstan sepanjang pipa, sehingga Re = G*D/mu juga konstan
    dan friction factor tidak berubah di sepanjang line.

    Bila dP/P1 kecil (< 10%), hasilnya konvergen ke Darcy biasa; rumus
    isotermal dipakai apa pun rasio dP-nya agar konsisten.

Referensi: Crane TP-410, Perry's Chemical Engineers' Handbook, GPSA.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

G_ACCEL = 9.80665
R_UNIVERSAL = 8.314462618       # J/mol-K


class HydraulicError(ValueError):
    pass


# ------------------------------------------------------------- dasar
def reynolds(density: float, velocity: float, id_m: float, viscosity: float) -> float:
    if viscosity <= 0:
        raise HydraulicError("Viskositas harus > 0.")
    return density * abs(velocity) * id_m / viscosity


def colebrook(re: float, rel_roughness: float) -> float:
    """
    Selesaikan Colebrook-White untuk friction factor Darcy.

        1/sqrt(f) = -2*log10( eps/(3.7*D) + 2.51/(Re*sqrt(f)) )

    Diselesaikan dengan iterasi titik-tetap pada x = 1/sqrt(f),
    diawali tebakan Swamee-Jain. Konvergen < 10 iterasi.
    """
    if re <= 0:
        return 0.0
    # tebakan awal Swamee-Jain
    f = 0.25 / (math.log10(rel_roughness / 3.7 + 5.74 / re ** 0.9)) ** 2
    x = 1.0 / math.sqrt(f)
    for _ in range(60):
        x_new = -2.0 * math.log10(rel_roughness / 3.7 + 2.51 * x / re)
        if abs(x_new - x) < 1e-12:
            x = x_new
            break
        x = x_new
    return 1.0 / x ** 2


def friction_factor(re: float, rel_roughness: float) -> tuple[float, str]:
    """
    Friction factor Darcy + label rezim aliran.

    Re < 2000        : laminar, f = 64/Re
    2000 <= Re < 4000: transisi - interpolasi linear, hasil TIDAK andal
    Re >= 4000       : turbulen, Colebrook-White
    """
    if re <= 0:
        return 0.0, "no flow"
    if re < 2000.0:
        return 64.0 / re, "laminar"
    if re < 4000.0:
        f_lam = 64.0 / 2000.0
        f_turb = colebrook(4000.0, rel_roughness)
        w = (re - 2000.0) / 2000.0
        return f_lam + w * (f_turb - f_lam), "critical / transisi"
    return colebrook(re, rel_roughness), "turbulen"


def velocity_from_volumetric(q_m3s: float, area_m2: float) -> float:
    if area_m2 <= 0:
        raise HydraulicError("Luas penampang harus > 0.")
    return q_m3s / area_m2


def erosional_velocity(density: float, c_factor: float = 100.0) -> float:
    """
    API RP 14E kecepatan erosional.

        Ve [ft/s] = C / sqrt(rho [lb/ft3])

    Dikonversi ke SI: Ve [m/s] = 1.2199 * C / sqrt(rho [kg/m3]).

    C = 100 untuk service kontinu, 125 intermitten (baja karbon tanpa
    inhibitor, fluida bebas pasir). Untuk service korosif C bisa turun
    ke 60; untuk material tahan korosi C bisa dinaikkan 150-200.

    Riwayat dan batasan (lihat basis_note di sizing.py untuk ringkasan
    ke user):
      - C=160 pertama kali dipakai US Navy semasa PD II untuk pipa baja
        karbon bebas padatan; API menurunkannya ke C=100 saat diadopsi
        ke RP 14E. Asal-usul penurunan ini sendiri tidak terdokumentasi
        dengan baik (Sani, Huizinga, Esaklul & Nesic, "Review of the API
        RP 14E Erosional Velocity Equation", Wear 428-429 (2019) 610-628,
        doi:10.1016/j.wear.2019.01.119).
      - Tinjauan yang sama menyimpulkan: persamaan ini TIDAK memberi
        panduan kuantitatif untuk dua skenario yang paling sering
        dijumpai di lapangan - saat ada padatan (pasir) dan saat erosi
        bercampur dengan korosi. Mengubah C-factor untuk kedua kasus itu
        adalah kebiasaan lapangan yang tidak didukung penurunan
        persamaannya sendiri.
      - Untuk service berpasir, Salama (SPE/OTC-8898, 2000; ASME J.
        Energy Resour. Technol. 122(2):71, doi:10.1115/1.483167)
        mengusulkan bentuk yang sama sekali berbeda:
            Ve = S * D * sqrt(rho_m) / sqrt(W)
        dengan W = laju produksi pasir dan S bergantung geometri
        (S=0.05 untuk bend). Ini BUKAN sekadar C yang berbeda - variabel
        pentingnya (ukuran pipa, laju pasir) tidak ada sama sekali di
        rumus API RP 14E. Bila laju padatan diketahui, pertimbangkan
        model itu atau model mekanistik DNV RP O501, bukan sekadar
        menurunkan C.
    """
    if density <= 0:
        raise HydraulicError("Densitas harus > 0 untuk kecepatan erosional.")
    return 1.219888 * c_factor / math.sqrt(density)


# ------------------------------------------------------- hasil perhitungan
@dataclass
class SegmentResult:
    """Hasil hidraulik satu ukuran pipa untuk satu line."""
    velocity: float                     # m/s (inlet untuk gas)
    velocity_outlet: float | None       # m/s (gas saja)
    reynolds: float
    friction_factor: float
    flow_regime: str
    relative_roughness: float

    dp_friction_pa: float               # rugi gesekan pipa lurus
    dp_fittings_pa: float               # rugi minor
    dp_static_pa: float                 # elevasi
    dp_equipment_pa: float              # dP peralatan yang diberikan user
    dp_total_pa: float
    dp_per_100m_pa: float               # gradien gesekan (lurus + fitting)

    p_inlet_pa: float
    p_outlet_pa: float

    velocity_head_pa: float
    k_total: float
    equivalent_length_m: float
    total_length_m: float               # lurus + equivalent

    mass_flow: float                    # kg/s
    volumetric_flow: float              # m3/s (kondisi inlet)
    density_inlet: float
    density_outlet: float | None

    mach_inlet: float | None = None
    mach_outlet: float | None = None
    choked: bool = False
    method: str = ""
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


# ------------------------------------------------------------ liquid
def solve_liquid(id_m: float,
                 area_m2: float,
                 mass_flow: float,
                 density: float,
                 viscosity: float,
                 length_m: float,
                 roughness_m: float,
                 k_total: float = 0.0,
                 elevation_change_m: float = 0.0,
                 p_inlet_pa: float = 101325.0,
                 dp_equipment_pa: float = 0.0) -> SegmentResult:
    """
    Aliran cair (incompressible). elevation_change_m positif = naik.
    """
    q = mass_flow / density
    v = velocity_from_volumetric(q, area_m2)
    re = reynolds(density, v, id_m, viscosity)
    rel_rough = roughness_m / id_m
    f, regime = friction_factor(re, rel_rough)

    vel_head = 0.5 * density * v ** 2
    dp_fric = f * (length_m / id_m) * vel_head
    dp_fit = k_total * vel_head
    dp_static = density * G_ACCEL * elevation_change_m
    dp_total = dp_fric + dp_fit + dp_static + dp_equipment_pa

    l_eq = (k_total * id_m / f) if f > 0 else 0.0
    l_tot = length_m + l_eq
    dp_per_100 = ((dp_fric + dp_fit) / l_tot * 100.0) if l_tot > 0 else 0.0

    warns: list[str] = []
    if regime == "critical / transisi":
        warns.append(
            "Re = {:.0f} berada di zona kritis (2000-4000). Friction factor "
            "tidak dapat diprediksi dengan andal di rentang ini - "
            "pertimbangkan ukuran lain agar aliran jelas laminar atau "
            "turbulen penuh.".format(re)
        )
    p_out = p_inlet_pa - dp_total
    if p_out <= 0:
        warns.append(
            "Tekanan keluar menjadi negatif ({:.3g} bar-a). Line terlalu "
            "kecil atau panjang untuk tekanan inlet yang tersedia.".format(p_out / 1e5)
        )

    return SegmentResult(
        velocity=v, velocity_outlet=None, reynolds=re, friction_factor=f,
        flow_regime=regime, relative_roughness=rel_rough,
        dp_friction_pa=dp_fric, dp_fittings_pa=dp_fit,
        dp_static_pa=dp_static, dp_equipment_pa=dp_equipment_pa,
        dp_total_pa=dp_total, dp_per_100m_pa=dp_per_100,
        p_inlet_pa=p_inlet_pa, p_outlet_pa=p_out,
        velocity_head_pa=vel_head, k_total=k_total,
        equivalent_length_m=l_eq, total_length_m=l_tot,
        mass_flow=mass_flow, volumetric_flow=q,
        density_inlet=density, density_outlet=density,
        method="Darcy-Weisbach + Colebrook-White (Crane TP-410)",
        warnings=warns,
    )


# --------------------------------------------------------- compressible
def solve_gas(id_m: float,
              area_m2: float,
              mass_flow: float,
              density_inlet: float,
              viscosity: float,
              length_m: float,
              roughness_m: float,
              p_inlet_pa: float,
              temperature_k: float,
              molar_mass: float | None = None,
              z_factor: float | None = None,
              gamma: float | None = None,
              speed_of_sound: float | None = None,
              k_total: float = 0.0,
              elevation_change_m: float = 0.0,
              dp_equipment_pa: float = 0.0) -> SegmentResult:
    """
    Aliran gas/vapour memakai persamaan isotermal.

    Rs*T diambil dari kondisi inlet sebagai P1/rho1, sehingga otomatis
    memasukkan faktor kompresibilitas Z tanpa perlu MW terpisah.
    """
    if p_inlet_pa <= 0:
        raise HydraulicError("Tekanan inlet harus > 0 (absolut).")

    g_flux = mass_flow / area_m2                 # kg/(m2.s)
    v1 = g_flux / density_inlet
    re = reynolds(density_inlet, v1, id_m, viscosity)   # = G*D/mu, konstan
    rel_rough = roughness_m / id_m
    f, regime = friction_factor(re, rel_rough)

    rt = p_inlet_pa / density_inlet              # = Z*R*T/M  [J/kg]
    resistance = f * length_m / id_m + k_total

    warns: list[str] = []

    # Batas choked isotermal: v_outlet = sqrt(Rs*T)
    p2_choke = g_flux * math.sqrt(rt)
    choked = False

    def residual(p2: float) -> float:
        return (p_inlet_pa ** 2 - p2 ** 2
                - g_flux ** 2 * rt * (resistance + 2.0 * math.log(p_inlet_pa / p2)))

    lo, hi = p2_choke * (1.0 + 1e-9), p_inlet_pa * (1.0 - 1e-12)
    if lo >= hi or residual(lo) < 0.0:
        # Tidak ada solusi subsonik: aliran tercekik (choked)
        choked = True
        p2 = p2_choke
        warns.append(
            "Aliran TERCEKIK (choked). Dengan ukuran ini, laju massa yang "
            "diminta tidak dapat lewat pada tekanan inlet yang tersedia - "
            "kecepatan mencapai sonik di outlet. Perbesar pipa atau naikkan "
            "tekanan inlet."
        )
    else:
        # residual maksimum di p2_choke lalu menurun monoton sampai p2 = P1,
        # jadi pada [lo, hi]: residual(lo) > 0 dan residual(hi) < 0.
        for _ in range(200):
            p2 = 0.5 * (lo + hi)
            if residual(p2) > 0.0:
                lo = p2
            else:
                hi = p2
            if hi - lo < max(1e-6, p_inlet_pa * 1e-12):
                break
        p2 = 0.5 * (lo + hi)

    rho2 = p2 / rt
    v2 = g_flux / rho2

    dp_fric_fit = p_inlet_pa - p2
    # Pisahkan porsi gesekan pipa vs fitting secara proporsional terhadap
    # resistansi masing-masing (pembagian pelaporan, bukan fisika terpisah).
    if resistance > 0:
        share_pipe = (f * length_m / id_m) / resistance
    else:
        share_pipe = 1.0
    dp_fric = dp_fric_fit * share_pipe
    dp_fit = dp_fric_fit * (1.0 - share_pipe)

    rho_avg = 0.5 * (density_inlet + rho2)
    dp_static = rho_avg * G_ACCEL * elevation_change_m
    dp_total = dp_fric_fit + dp_static + dp_equipment_pa

    l_eq = (k_total * id_m / f) if f > 0 else 0.0
    l_tot = length_m + l_eq
    dp_per_100 = (dp_fric_fit / l_tot * 100.0) if l_tot > 0 else 0.0

    # Mach number
    a1 = speed_of_sound
    if a1 is None and gamma:
        a1 = math.sqrt(gamma * rt)
    mach1 = v1 / a1 if a1 else None
    # Isotermal: Rs*T konstan sepanjang pipa, jadi kecepatan suara juga tetap.
    mach2 = v2 / a1 if a1 else None

    dp_ratio = (p_inlet_pa - p2) / p_inlet_pa
    if dp_ratio > 0.40 and not choked:
        warns.append(
            "Penurunan tekanan {:.0f}% dari tekanan inlet. Asumsi isotermal "
            "mulai lemah; untuk line panjang bertekanan-turun besar "
            "pertimbangkan perhitungan bertahap per segmen.".format(dp_ratio * 100)
        )
    if mach2 is not None and mach2 > 0.3 and not choked:
        warns.append(
            "Mach outlet {:.2f} - efek kompresibilitas signifikan dan "
            "kebisingan bisa tinggi. Praktik umum membatasi Mach < 0.3 "
            "untuk line proses, < 0.5 untuk vent/flare.".format(mach2)
        )
    if regime == "critical / transisi":
        warns.append(
            "Re = {:.0f} berada di zona kritis (2000-4000); friction factor "
            "tidak andal.".format(re)
        )

    return SegmentResult(
        velocity=v1, velocity_outlet=v2, reynolds=re, friction_factor=f,
        flow_regime=regime, relative_roughness=rel_rough,
        dp_friction_pa=dp_fric, dp_fittings_pa=dp_fit,
        dp_static_pa=dp_static, dp_equipment_pa=dp_equipment_pa,
        dp_total_pa=dp_total, dp_per_100m_pa=dp_per_100,
        p_inlet_pa=p_inlet_pa, p_outlet_pa=p_inlet_pa - dp_total,
        velocity_head_pa=0.5 * density_inlet * v1 ** 2,
        k_total=k_total, equivalent_length_m=l_eq, total_length_m=l_tot,
        mass_flow=mass_flow, volumetric_flow=mass_flow / density_inlet,
        density_inlet=density_inlet, density_outlet=rho2,
        mach_inlet=mach1, mach_outlet=mach2, choked=choked,
        method="Isothermal compressible flow (GPSA/Crane TP-410)",
        warnings=warns,
    )
