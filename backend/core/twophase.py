"""
Aliran dua-fasa gas-cair.

Tiga korelasi disediakan:

  1. Beggs & Brill (1973, dengan koreksi Payne 1979)  -> default
     Mekanistik-empiris, memprediksi flow regime dan liquid holdup,
     berlaku untuk segala sudut inklinasi (horizontal, naik, turun).
     Ini yang lazim dipakai untuk flowline & piping proses.

     Koreksi Payne bukan sekadar penyesuaian teoretis: diturunkan dari
     Payne, Palmer, Brill & Beggs, "Evaluation of Inclined-Pipe,
     Two-Phase Liquid Holdup and Pressure-Loss Correlations Using
     Experimental Data", JPT 31(9):1198-1208 (1979), doi:10.2118/6874-PA
     - eksperimen aliran gas/air pada pipa 2 inci sepanjang 550 kaki
     dengan profil hilly-terrain (naik-turun berulang), memvalidasi
     Beggs & Brill (dengan/tanpa kombinasi Guzhov et al.) terhadap data
     lapangan sungguhan.

  2. Lockhart-Martinelli (Chisholm 1967)
     Multiplier dua-fasa terhadap dP satu-fasa. Cepat, cocok untuk
     line horizontal dengan fraksi uap rendah-sedang.

  3. Homogeneous (no-slip)
     Memperlakukan campuran sebagai satu fluida dengan densitas dan
     viskositas rata-rata. Wajar untuk aliran dispersed berkecepatan
     tinggi; terlalu optimis untuk aliran stratified.

Batasan yang harus disadari: ketiganya adalah korelasi empiris dengan
akurasi tipikal +/-20 sampai +/-50% pada dP. Untuk line dua-fasa yang
kritikal, hasil di sini adalah screening - bukan pengganti simulator
multiphase khusus.

Kecepatan erosional API RP 14E dihitung dari densitas campuran no-slip,
sesuai bunyi RP-nya.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .hydraulics import G_ACCEL, colebrook, friction_factor, reynolds


class TwoPhaseError(ValueError):
    pass


# --------------------------------------------------------------- hasil
@dataclass
class TwoPhaseResult:
    correlation: str
    flow_regime: str

    v_sl: float                 # superficial liquid velocity, m/s
    v_sg: float                 # superficial gas velocity, m/s
    v_mix: float                # mixture velocity, m/s
    lambda_l: float             # no-slip liquid holdup
    holdup_l: float             # slip liquid holdup (HL)

    density_noslip: float       # kg/m3
    density_slip: float         # kg/m3
    viscosity_noslip: float     # Pa.s

    reynolds_noslip: float
    friction_factor_tp: float

    dp_friction_pa: float
    dp_static_pa: float
    dp_acceleration_pa: float
    dp_fittings_pa: float
    dp_total_pa: float
    dp_per_100m_pa: float

    froude: float
    quality: float              # fraksi massa uap
    gvf: float                  # gas volume fraction (in-situ)
    erosional_velocity: float   # m/s (API RP 14E)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


# ---------------------------------------------------------- Beggs & Brill
_BB_HOLDUP = {
    "segregated":  (0.980, 0.4846, 0.0868),
    "intermittent": (0.845, 0.5351, 0.0173),
    "distributed": (1.065, 0.5824, 0.0609),
}
_BB_UPHILL = {
    "segregated":  (0.011, -3.7680, 3.5390, -1.6140),
    "intermittent": (2.960, 0.3050, -0.4473, 0.0978),
    # distributed: C = 0 (tidak ada koreksi inklinasi naik)
}
_BB_DOWNHILL = (4.700, -0.3692, 0.1244, -0.5056)


def _bb_regime(lambda_l: float, n_fr: float) -> tuple[str, dict]:
    l1 = 316.0 * lambda_l ** 0.302
    l2 = 0.0009252 * lambda_l ** -2.4684
    l3 = 0.10 * lambda_l ** -1.4516
    l4 = 0.5 * lambda_l ** -6.738
    lim = {"L1": l1, "L2": l2, "L3": l3, "L4": l4}

    if (lambda_l < 0.01 and n_fr < l1) or (lambda_l >= 0.01 and n_fr < l2):
        return "segregated", lim
    if lambda_l >= 0.01 and l2 <= n_fr <= l3:
        return "transition", lim
    if (0.01 <= lambda_l < 0.4 and l3 < n_fr <= l1) or \
       (lambda_l >= 0.4 and l3 < n_fr <= l4):
        return "intermittent", lim
    return "distributed", lim


def _bb_holdup_horizontal(regime: str, lambda_l: float, n_fr: float) -> float:
    a, b, c = _BB_HOLDUP[regime]
    hl0 = a * lambda_l ** b / n_fr ** c
    return max(hl0, lambda_l)          # HL(0) tidak boleh < lambda_L


def _bb_incline_factor(regime: str, lambda_l: float, n_lv: float,
                       n_fr: float, theta_rad: float) -> float:
    if abs(theta_rad) < 1e-9:
        return 1.0
    if theta_rad > 0:
        if regime == "distributed":
            c = 0.0
        else:
            d, e, f, g = _BB_UPHILL[regime]
            arg = d * lambda_l ** e * n_lv ** f * n_fr ** g
            c = (1.0 - lambda_l) * math.log(max(arg, 1e-300))
    else:
        d, e, f, g = _BB_DOWNHILL
        arg = d * lambda_l ** e * n_lv ** f * n_fr ** g
        c = (1.0 - lambda_l) * math.log(max(arg, 1e-300))
    c = max(c, 0.0)
    s18 = math.sin(1.8 * theta_rad)
    return 1.0 + c * (s18 - 0.333 * s18 ** 3)


def beggs_brill(id_m: float,
                area_m2: float,
                m_liquid: float,
                m_gas: float,
                rho_l: float,
                rho_g: float,
                mu_l: float,
                mu_g: float,
                surface_tension: float,
                length_m: float,
                roughness_m: float,
                inclination_deg: float = 0.0,
                pressure_pa: float = 101325.0,
                k_total: float = 0.0,
                payne_correction: bool = True,
                c_factor: float = 100.0) -> TwoPhaseResult:
    """
    Beggs & Brill dengan koreksi Payne.

    inclination_deg: positif = naik, negatif = turun.
    m_liquid / m_gas dalam kg/s.
    """
    if m_liquid < 0 or m_gas < 0:
        raise TwoPhaseError("Laju massa tidak boleh negatif.")
    if m_liquid + m_gas <= 0:
        raise TwoPhaseError("Total laju massa harus > 0.")
    if surface_tension <= 0:
        raise TwoPhaseError("Tegangan permukaan harus > 0.")

    warns: list[str] = []
    theta = math.radians(inclination_deg)

    v_sl = (m_liquid / rho_l) / area_m2
    v_sg = (m_gas / rho_g) / area_m2
    v_m = v_sl + v_sg
    lam_l = v_sl / v_m if v_m > 0 else 0.0
    lam_l = min(max(lam_l, 1e-9), 1.0 - 1e-12)

    n_fr = v_m ** 2 / (G_ACCEL * id_m)
    n_lv = v_sl * (rho_l / (G_ACCEL * surface_tension)) ** 0.25

    regime, lim = _bb_regime(lam_l, n_fr)

    if regime == "transition":
        # interpolasi antara segregated dan intermittent
        a_w = (lim["L3"] - n_fr) / (lim["L3"] - lim["L2"])
        a_w = min(max(a_w, 0.0), 1.0)
        hl_seg = (_bb_holdup_horizontal("segregated", lam_l, n_fr)
                  * _bb_incline_factor("segregated", lam_l, n_lv, n_fr, theta))
        hl_int = (_bb_holdup_horizontal("intermittent", lam_l, n_fr)
                  * _bb_incline_factor("intermittent", lam_l, n_lv, n_fr, theta))
        hl = a_w * hl_seg + (1.0 - a_w) * hl_int
        regime_label = "transition (segregated/intermittent)"
    else:
        hl = (_bb_holdup_horizontal(regime, lam_l, n_fr)
              * _bb_incline_factor(regime, lam_l, n_lv, n_fr, theta))
        regime_label = regime

    if payne_correction and abs(theta) > 1e-9:
        hl *= 0.924 if theta > 0 else 0.685
    hl = min(max(hl, lam_l), 1.0)

    rho_n = rho_l * lam_l + rho_g * (1.0 - lam_l)
    mu_n = mu_l * lam_l + mu_g * (1.0 - lam_l)
    rho_s = rho_l * hl + rho_g * (1.0 - hl)

    re_n = rho_n * v_m * id_m / mu_n
    f_n, _ = friction_factor(re_n, roughness_m / id_m)

    # rasio friction factor dua-fasa terhadap no-slip
    y = lam_l / hl ** 2
    if abs(y - 1.0) < 1e-9:
        s = 0.0
    elif 1.0 < y < 1.2:
        s = math.log(2.2 * y - 1.2)
    else:
        ly = math.log(y)
        denom = (-0.0523 + 3.182 * ly - 0.8725 * ly ** 2 + 0.01853 * ly ** 4)
        s = ly / denom if abs(denom) > 1e-12 else 0.0
    s = min(s, 50.0)
    f_tp = f_n * math.exp(s)

    dpdl_fric = f_tp * rho_n * v_m ** 2 / (2.0 * id_m)
    dpdl_elev = rho_s * G_ACCEL * math.sin(theta)

    # suku akselerasi (Ek). Diabaikan bila mendekati 1 (aliran mendekati sonik).
    e_k = v_m * v_sg * rho_s / pressure_pa if pressure_pa > 0 else 0.0
    if e_k >= 0.95:
        warns.append(
            "Suku akselerasi Ek = {:.3f} mendekati 1 - aliran mendekati "
            "kondisi sonik. Hasil tidak dapat dipercaya; perbesar pipa.".format(e_k)
        )
        e_k = 0.0
    denom_ek = 1.0 - e_k

    dp_fric = dpdl_fric * length_m / denom_ek
    dp_elev = dpdl_elev * length_m / denom_ek
    dp_accel = (dp_fric + dp_elev) * e_k
    dp_fit = k_total * 0.5 * rho_n * v_m ** 2

    dp_total = dp_fric + dp_elev + dp_fit
    l_eq = (k_total * id_m / f_tp) if f_tp > 0 else 0.0
    l_tot = length_m + l_eq
    dp_100 = ((dp_fric + dp_fit) / l_tot * 100.0) if l_tot > 0 else 0.0

    x_quality = m_gas / (m_gas + m_liquid)
    gvf = 1.0 - hl
    v_e = 1.219888 * c_factor / math.sqrt(rho_n)

    if regime in ("segregated",) and abs(inclination_deg) < 1e-9:
        warns.append(
            "Flow regime segregated (stratified/wavy/annular) - waspadai "
            "slug pada perubahan elevasi dan getaran pada belokan."
        )
    if regime_label.startswith("intermittent"):
        warns.append(
            "Flow regime intermittent (slug/plug) - gaya slug pada elbow "
            "dan tee perlu dicek untuk desain support pipa."
        )
    if v_m > v_e:
        warns.append(
            "Kecepatan campuran {:.1f} m/s melebihi batas erosional API RP 14E "
            "{:.1f} m/s (C={:.0f}).".format(v_m, v_e, c_factor)
        )

    return TwoPhaseResult(
        correlation="Beggs & Brill (1973)" + (" + Payne (1979)" if payne_correction else ""),
        flow_regime=regime_label,
        v_sl=v_sl, v_sg=v_sg, v_mix=v_m,
        lambda_l=lam_l, holdup_l=hl,
        density_noslip=rho_n, density_slip=rho_s, viscosity_noslip=mu_n,
        reynolds_noslip=re_n, friction_factor_tp=f_tp,
        dp_friction_pa=dp_fric, dp_static_pa=dp_elev,
        dp_acceleration_pa=dp_accel, dp_fittings_pa=dp_fit,
        dp_total_pa=dp_total, dp_per_100m_pa=dp_100,
        froude=n_fr, quality=x_quality, gvf=gvf,
        erosional_velocity=v_e, warnings=warns,
    )


# ------------------------------------------------- Lockhart-Martinelli
def lockhart_martinelli(id_m: float,
                        area_m2: float,
                        m_liquid: float,
                        m_gas: float,
                        rho_l: float,
                        rho_g: float,
                        mu_l: float,
                        mu_g: float,
                        length_m: float,
                        roughness_m: float,
                        elevation_change_m: float = 0.0,
                        k_total: float = 0.0,
                        c_factor: float = 100.0) -> TwoPhaseResult:
    """
    Multiplier Lockhart-Martinelli dengan konstanta Chisholm.

    Parameter X^2 = (dP/dL)_L / (dP/dL)_G, keduanya dihitung seolah fasa
    tersebut mengalir SENDIRIAN memenuhi pipa. Multiplier:
        phi_L^2 = 1 + C/X + 1/X^2
    Konstanta C bergantung rezim masing-masing fasa (20/12/10/5).
    """
    warns: list[str] = []
    rel = roughness_m / id_m

    v_sl = (m_liquid / rho_l) / area_m2
    v_sg = (m_gas / rho_g) / area_m2
    v_m = v_sl + v_sg

    re_l = rho_l * v_sl * id_m / mu_l
    re_g = rho_g * v_sg * id_m / mu_g
    f_l, _ = friction_factor(re_l, rel)
    f_g, _ = friction_factor(re_g, rel)

    dpdl_l = f_l * rho_l * v_sl ** 2 / (2.0 * id_m)
    dpdl_g = f_g * rho_g * v_sg ** 2 / (2.0 * id_m)
    if dpdl_g <= 0 or dpdl_l <= 0:
        raise TwoPhaseError(
            "Lockhart-Martinelli membutuhkan kedua fasa mengalir (>0)."
        )

    x_param = math.sqrt(dpdl_l / dpdl_g)
    turb_l, turb_g = re_l >= 2000.0, re_g >= 2000.0
    if turb_l and turb_g:
        c_ch, regime = 20.0, "turbulent-turbulent (tt)"
    elif not turb_l and turb_g:
        c_ch, regime = 12.0, "laminar-turbulent (vt)"
    elif turb_l and not turb_g:
        c_ch, regime = 10.0, "turbulent-laminar (tv)"
    else:
        c_ch, regime = 5.0, "laminar-laminar (vv)"

    phi_l2 = 1.0 + c_ch / x_param + 1.0 / x_param ** 2
    dpdl_tp = phi_l2 * dpdl_l

    lam_l = v_sl / v_m if v_m > 0 else 0.0
    # Holdup Lockhart-Martinelli (korelasi Chisholm untuk void fraction)
    hl = 1.0 / (1.0 + x_param ** -0.8) if x_param > 0 else lam_l
    hl = min(max(hl, 1e-6), 1.0)

    rho_n = rho_l * lam_l + rho_g * (1.0 - lam_l)
    mu_n = mu_l * lam_l + mu_g * (1.0 - lam_l)
    rho_s = rho_l * hl + rho_g * (1.0 - hl)

    dp_fric = dpdl_tp * length_m
    dp_elev = rho_s * G_ACCEL * elevation_change_m
    dp_fit = k_total * 0.5 * rho_n * v_m ** 2
    dp_total = dp_fric + dp_elev + dp_fit

    f_tp = dpdl_tp * 2.0 * id_m / (rho_n * v_m ** 2) if v_m > 0 else 0.0
    l_eq = (k_total * id_m / f_tp) if f_tp > 0 else 0.0
    l_tot = length_m + l_eq
    dp_100 = ((dp_fric + dp_fit) / l_tot * 100.0) if l_tot > 0 else 0.0

    v_e = 1.219888 * c_factor / math.sqrt(rho_n)
    warns.append(
        "Lockhart-Martinelli tidak memodelkan flow regime atau efek "
        "inklinasi. Untuk line dengan perubahan elevasi, pakai Beggs & Brill."
    )
    if v_m > v_e:
        warns.append(
            "Kecepatan campuran {:.1f} m/s melebihi batas erosional API RP 14E "
            "{:.1f} m/s.".format(v_m, v_e)
        )

    return TwoPhaseResult(
        correlation="Lockhart-Martinelli / Chisholm ({})".format(regime),
        flow_regime="X = {:.3f}, C = {:.0f}".format(x_param, c_ch),
        v_sl=v_sl, v_sg=v_sg, v_mix=v_m,
        lambda_l=lam_l, holdup_l=hl,
        density_noslip=rho_n, density_slip=rho_s, viscosity_noslip=mu_n,
        reynolds_noslip=rho_n * v_m * id_m / mu_n,
        friction_factor_tp=f_tp,
        dp_friction_pa=dp_fric, dp_static_pa=dp_elev,
        dp_acceleration_pa=0.0, dp_fittings_pa=dp_fit,
        dp_total_pa=dp_total, dp_per_100m_pa=dp_100,
        froude=v_m ** 2 / (G_ACCEL * id_m), quality=m_gas / (m_gas + m_liquid),
        gvf=1.0 - hl, erosional_velocity=v_e, warnings=warns,
    )


# ---------------------------------------------------------- homogeneous
def homogeneous(id_m: float,
                area_m2: float,
                m_liquid: float,
                m_gas: float,
                rho_l: float,
                rho_g: float,
                mu_l: float,
                mu_g: float,
                length_m: float,
                roughness_m: float,
                elevation_change_m: float = 0.0,
                k_total: float = 0.0,
                c_factor: float = 100.0) -> TwoPhaseResult:
    """Model no-slip: campuran diperlakukan sebagai satu fluida homogen."""
    v_sl = (m_liquid / rho_l) / area_m2
    v_sg = (m_gas / rho_g) / area_m2
    v_m = v_sl + v_sg
    lam_l = v_sl / v_m if v_m > 0 else 0.0

    rho_n = rho_l * lam_l + rho_g * (1.0 - lam_l)
    mu_n = mu_l * lam_l + mu_g * (1.0 - lam_l)

    re = rho_n * v_m * id_m / mu_n
    f, regime = friction_factor(re, roughness_m / id_m)

    dp_fric = f * (length_m / id_m) * 0.5 * rho_n * v_m ** 2
    dp_elev = rho_n * G_ACCEL * elevation_change_m
    dp_fit = k_total * 0.5 * rho_n * v_m ** 2
    dp_total = dp_fric + dp_elev + dp_fit

    l_eq = (k_total * id_m / f) if f > 0 else 0.0
    l_tot = length_m + l_eq
    dp_100 = ((dp_fric + dp_fit) / l_tot * 100.0) if l_tot > 0 else 0.0
    v_e = 1.219888 * c_factor / math.sqrt(rho_n)

    warns = [
        "Model homogeneous mengabaikan slip antar fasa. Untuk aliran "
        "stratified atau slug, dP sebenarnya bisa jauh lebih besar - "
        "bandingkan dengan Beggs & Brill."
    ]
    if v_m > v_e:
        warns.append(
            "Kecepatan campuran {:.1f} m/s melebihi batas erosional API RP 14E "
            "{:.1f} m/s.".format(v_m, v_e)
        )

    return TwoPhaseResult(
        correlation="Homogeneous / no-slip ({})".format(regime),
        flow_regime="homogeneous (tanpa prediksi regime)",
        v_sl=v_sl, v_sg=v_sg, v_mix=v_m,
        lambda_l=lam_l, holdup_l=lam_l,
        density_noslip=rho_n, density_slip=rho_n, viscosity_noslip=mu_n,
        reynolds_noslip=re, friction_factor_tp=f,
        dp_friction_pa=dp_fric, dp_static_pa=dp_elev,
        dp_acceleration_pa=0.0, dp_fittings_pa=dp_fit,
        dp_total_pa=dp_total, dp_per_100m_pa=dp_100,
        froude=v_m ** 2 / (G_ACCEL * id_m),
        quality=m_gas / (m_gas + m_liquid), gvf=1.0 - lam_l,
        erosional_velocity=v_e, warnings=warns,
    )


CORRELATIONS = {
    "beggs_brill": "Beggs & Brill + Payne (default, segala inklinasi)",
    "lockhart_martinelli": "Lockhart-Martinelli / Chisholm (horizontal)",
    "homogeneous": "Homogeneous no-slip (screening cepat)",
}
