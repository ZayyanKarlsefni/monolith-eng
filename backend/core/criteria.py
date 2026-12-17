"""
Kriteria sizing: batas kecepatan, batas pressure drop, erosional velocity,
Mach number, dan NPSH.

PENTING - soal standar:
    ASME B31.1 / B31.3 TIDAK mengatur ukuran pipa berdasarkan hidraulik.
    Kode tersebut mengatur pressure design (ketebalan dinding, rating,
    tegangan). Batas kecepatan dan pressure drop di bawah ini berasal dari
    praktik industri yang lazim dipakai sebagai basis piping specification:

      - Ludwig, "Applied Process Design for Chemical and Petrochemical
        Plants", Vol. 1, Bab 2
      - GPSA Engineering Data Book, Section 17 (Fluid Flow & Piping)
      - Perry's Chemical Engineers' Handbook, Section 6
      - API RP 14E (erosional velocity untuk service dua-fasa/gas)
      - Crane TP-410

    Setiap perusahaan punya angka sendiri di piping spec masing-masing.
    Semua nilai di sini adalah DEFAULT dan dimaksudkan untuk diedit.
    Selalu verifikasi terhadap project piping specification sebelum
    dipakai untuk desain.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

BAR = 1e5


@dataclass
class ServiceCriteria:
    key: str
    label: str
    phase: str                       # "liquid" | "gas" | "steam" | "twophase"
    v_min: float | None              # m/s
    v_max: float | None              # m/s
    dp_per_100m_max: float | None    # Pa/100 m
    mach_max: float | None = None
    erosional_c: float | None = None   # C API RP 14E; None = tidak dicek
    note: str = ""
    source: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["dp_per_100m_max_bar"] = (self.dp_per_100m_max / BAR
                                    if self.dp_per_100m_max else None)
        return d


# ------------------------------------------------------------ katalog
_C = ServiceCriteria
SERVICES: dict[str, ServiceCriteria] = {s.key: s for s in [
    # ------------------------------------------------------------ liquid
    _C("pump_suction", "Pump suction - liquid dingin (subcooled)", "liquid",
       0.6, 1.5, 0.05 * BAR, erosional_c=None,
       note="Jaga kecepatan rendah agar NPSHa tidak tergerus. Selalu cek NPSH.",
       source="Ludwig Vol.1 Tabel 2-2 / GPSA Sec.17"),
    _C("pump_suction_boiling", "Pump suction - liquid mendidih / saturated", "liquid",
       0.3, 0.9, 0.02 * BAR,
       note="Liquid di titik didihnya (kolom bottoms, reboiler, LPG). "
            "Margin NPSH sangat tipis - gunakan batas paling konservatif.",
       source="Ludwig Vol.1 / praktik proses"),
    _C("pump_discharge", "Pump discharge - liquid", "liquid",
       1.0, 3.5, 1.0 * BAR,
       note="Batas atas ditentukan ekonomi (biaya daya vs biaya pipa), "
            "bukan keselamatan.",
       source="Ludwig Vol.1 Tabel 2-2"),
    _C("process_liquid", "Process liquid line - umum", "liquid",
       1.0, 3.0, 0.5 * BAR,
       source="GPSA Sec.17 / Perry's Sec.6"),
    _C("gravity_drain", "Gravity flow / drain / overflow", "liquid",
       0.3, 1.2, 0.02 * BAR,
       note="Digerakkan head statik saja. Jaga line berjalan penuh dan "
            "sediakan venting agar tidak siphon-lock.",
       source="Ludwig Vol.1"),
    _C("cooling_water_header", "Cooling water - header", "liquid",
       1.5, 3.5, 0.3 * BAR,
       note="Di bawah ~1 m/s fouling menumpuk; di atas ~3.5 m/s erosi-korosi "
            "pada tube dan elbow.",
       source="GPSA / praktik utilitas"),
    _C("cooling_water_branch", "Cooling water - branch ke equipment", "liquid",
       1.0, 2.5, 0.3 * BAR, source="GPSA / praktik utilitas"),
    _C("boiler_feedwater", "Boiler feedwater", "liquid",
       2.0, 5.0, 1.5 * BAR,
       note="Kecepatan tinggi diterima karena line pendek dan bertekanan tinggi.",
       source="Praktik power plant"),
    _C("viscous_liquid", "Liquid kental (> 100 cP)", "liquid",
       0.3, 1.2, 0.5 * BAR,
       note="Aliran biasanya laminar. dP naik linear terhadap kecepatan, "
            "bukan kuadratik.",
       source="Ludwig Vol.1"),
    _C("slurry", "Slurry / liquid berpadatan", "liquid",
       1.2, 3.0, 0.7 * BAR,
       note="v_min adalah kecepatan pengendapan - di bawah itu padatan "
            "mengendap dan menyumbat line. v_max dibatasi erosi. "
            "Kecepatan kritis sebenarnya bergantung ukuran & densitas partikel "
            "(korelasi Durand) - angka ini indikatif.",
       source="Praktik slurry / Durand"),
    _C("tank_transfer", "Tank / vessel transfer line", "liquid",
       1.0, 3.0, 0.4 * BAR, source="Ludwig Vol.1"),
    _C("liquid_pipeline", "Liquid pipeline / long transfer", "liquid",
       1.0, 2.5, 0.15 * BAR,
       note="Line panjang: optimasi ekonomi mendorong kecepatan rendah.",
       source="Praktik pipeline"),
    _C("hydrocarbon_liquid", "Hydrocarbon liquid - umum", "liquid",
       1.0, 4.5, 0.7 * BAR, erosional_c=100.0,
       note="API RP 14E dicek karena service produksi hidrokarbon.",
       source="API RP 14E / GPSA"),

    # --------------------------------------------------------------- gas
    _C("process_gas", "Process gas / vapour - umum", "gas",
       None, 30.0, 0.3 * BAR, mach_max=0.3, erosional_c=100.0,
       source="GPSA Sec.17 / API RP 14E"),
    _C("compressor_suction", "Compressor suction", "gas",
       None, 20.0, 0.05 * BAR, mach_max=0.2, erosional_c=100.0,
       note="dP di suction langsung memakan kapasitas dan daya kompresor.",
       source="GPSA Sec.13 & 17"),
    _C("compressor_discharge", "Compressor discharge", "gas",
       None, 30.0, 0.3 * BAR, mach_max=0.3, erosional_c=100.0,
       source="GPSA Sec.13 & 17"),
    _C("gas_pipeline", "Gas pipeline / transmission", "gas",
       None, 20.0, 0.1 * BAR, mach_max=0.2, erosional_c=100.0,
       note="Kecepatan rendah menekan biaya kompresi dan kebisingan.",
       source="GPSA / praktik pipeline"),
    _C("instrument_air", "Instrument air / utility air", "gas",
       None, 20.0, 0.15 * BAR, mach_max=0.3,
       source="Praktik utilitas"),
    _C("vent_atmospheric", "Vent ke atmosfer", "gas",
       None, 60.0, None, mach_max=0.5,
       note="Kebisingan menjadi penentu di atas ~40 m/s.",
       source="Praktik / API 521"),
    _C("flare_header", "Flare header / relief discharge", "gas",
       None, 80.0, None, mach_max=0.5,
       note="API STD 521 membatasi Mach 0.5 di header flare (0.7 untuk "
            "kondisi lepas sesaat) demi mencegah getaran akustik. "
            "Backpressure built-up ke PSV dihitung di modul PSV, dari "
            "discharge line yang didefinisikan di sana.",
       source="API STD 521"),
    _C("psv_inlet", "PSV inlet line", "gas",
       None, 60.0, None, mach_max=0.5,
       note="API 520 Part II: rugi tekanan non-recoverable di inlet PSV "
            "harus < 3% dari set pressure, jika tidak katup akan chatter. "
            "Kriteria 3% itu dicek terhadap dP TOTAL line, bukan per 100 m - "
            "pemeriksaannya ada di modul PSV, yang menghitungnya pada "
            "kapasitas RATED valve.",
       source="API STD 520 Part II"),

    # ------------------------------------------------------------- steam
    _C("steam_saturated", "Steam - saturated, header utama", "steam",
       None, 35.0, 0.5 * BAR, mach_max=0.3,
       note="Kecepatan tinggi pada steam basah menyebabkan erosi tetesan air "
            "di elbow. Sediakan steam trap dan pocket drain.",
       source="Ludwig Vol.1 / praktik steam"),
    _C("steam_saturated_branch", "Steam - saturated, branch", "steam",
       None, 25.0, 0.5 * BAR, mach_max=0.3, source="Praktik steam"),
    _C("steam_superheated", "Steam - superheated", "steam",
       None, 60.0, 0.7 * BAR, mach_max=0.3,
       note="Steam kering, tidak ada erosi tetesan, kecepatan boleh lebih tinggi.",
       source="Ludwig Vol.1 / praktik power plant"),
    _C("steam_exhaust", "Steam - exhaust / vakum", "steam",
       None, 75.0, 0.2 * BAR, mach_max=0.4,
       note="Densitas sangat rendah, kecepatan tinggi tak terhindarkan.",
       source="Ludwig Vol.1"),
    _C("condensate", "Condensate return", "steam",
       0.5, 2.0, 0.3 * BAR,
       note="Sering dua-fasa akibat flash steam. Bila fraksi flash > 5%, "
            "gunakan mode two-phase.",
       source="Praktik steam"),

    # ---------------------------------------------------------- two-phase
    _C("twophase_general", "Two-phase - line proses umum", "twophase",
       None, None, 0.5 * BAR, erosional_c=100.0,
       note="Ukuran ditentukan kecepatan erosional API RP 14E dan flow "
            "regime, bukan batas kecepatan tunggal.",
       source="API RP 14E"),
    _C("twophase_flowline", "Two-phase - flowline / gathering", "twophase",
       None, None, 0.3 * BAR, erosional_c=100.0,
       note="Hindari rezim slug pada line panjang berundulasi.",
       source="API RP 14E"),
    _C("twophase_intermittent", "Two-phase - service intermitten", "twophase",
       None, None, 0.7 * BAR, erosional_c=125.0,
       note="C = 125 diizinkan API RP 14E untuk service tidak kontinu.",
       source="API RP 14E"),
    _C("twophase_corrosive", "Two-phase - service korosif (tanpa inhibitor)", "twophase",
       None, None, 0.5 * BAR, erosional_c=60.0,
       note="C diturunkan karena erosi-korosi. Bila ada inhibitor atau "
            "material tahan korosi, C 150-200 dapat dibenarkan dengan "
            "justifikasi material. PENTING: tinjauan literatur (Sani et al., "
            "Wear 428-429 (2019) 610-628) menyimpulkan API RP 14E tidak "
            "memberi panduan kuantitatif untuk kondisi erosi+korosi gabungan "
            "- menurunkan C adalah kebiasaan lapangan, bukan hasil turunan "
            "persamaan. Untuk keputusan material/inhibitor yang kritikal, "
            "pakai model erosi-korosi mekanistik (mis. DNV RP O501, atau "
            "software erosi berbasis CFD), bukan C-factor saja.",
       source="API RP 14E cat. 2.5 / kritik: Sani et al. 2019"),
    _C("twophase_sand_laden", "Two-phase - mengandung padatan/pasir (laju diketahui)", "twophase",
       None, None, 0.5 * BAR, erosional_c=None,
       note="API RP 14E TIDAK berlaku untuk fluida berpasir - C-factor "
            "bukan fungsi laju padatan sama sekali. Salama (ASME J. Energy "
            "Resour. Technol. 122(2):71, 2000) mengusulkan bentuk berbeda: "
            "Ve = S*D*sqrt(rho_m)/sqrt(W), dengan W = laju produksi pasir "
            "dan S bergantung geometri (S=0.05 untuk bend). Modul ini belum "
            "mengimplementasikan rumus itu - service ini TIDAK ada check "
            "erosional otomatis. Hitung manual dari referensi tersebut, "
            "atau konsultasikan model DNV RP O501.",
       source="Salama, ASME JERT 122(2):71 (2000), doi:10.1115/1.483167"),
]}


def list_services(phase: str | None = None) -> list[dict]:
    out = [s.to_dict() for s in SERVICES.values()
           if phase is None or s.phase == phase]
    return out


# ------------------------------------------------------------- evaluasi
@dataclass
class Check:
    name: str
    value: float | None
    limit_low: float | None
    limit_high: float | None
    unit: str
    status: str            # "PASS" | "FAIL" | "WARN" | "N/A"
    message: str
    basis: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Verdict:
    overall: str                      # "PASS" | "FAIL" | "WARN"
    checks: list[Check] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.overall in ("PASS", "WARN")

    def to_dict(self) -> dict:
        return {"overall": self.overall,
                "checks": [c.to_dict() for c in self.checks]}


def _range_check(name: str, value: float, lo: float | None, hi: float | None,
                 unit: str, basis: str,
                 low_is_warn: bool = False) -> Check:
    if lo is None and hi is None:
        return Check(name, value, lo, hi, unit, "N/A", "Tidak ada batas.", basis)
    if lo is not None and value < lo:
        status = "WARN" if low_is_warn else "FAIL"
        return Check(name, value, lo, hi, unit, status,
                     "{:.3g} {} di bawah batas minimum {:.3g} {}.".format(
                         value, unit, lo, unit), basis)
    if hi is not None and value > hi:
        return Check(name, value, lo, hi, unit, "FAIL",
                     "{:.3g} {} melebihi batas maksimum {:.3g} {}.".format(
                         value, unit, hi, unit), basis)
    if hi is not None and value > 0.95 * hi:
        return Check(name, value, lo, hi, unit, "WARN",
                     "{:.3g} {} berada dalam 5% dari batas maksimum "
                     "{:.3g} {} - margin sangat tipis.".format(
                         value, unit, hi, unit), basis)
    return Check(name, value, lo, hi, unit, "PASS",
                 "{:.3g} {} dalam batas.".format(value, unit), basis)


@dataclass
class CriteriaOverrides:
    """Nilai yang menimpa default service. None = pakai default."""
    v_min: float | None = None
    v_max: float | None = None
    dp_per_100m_max: float | None = None
    dp_total_max: float | None = None       # Pa - batas dP seluruh line
    mach_max: float | None = None
    erosional_c: float | None = None
    p_outlet_min: float | None = None       # Pa absolut


def evaluate(service_key: str,
             velocity: float,
             dp_per_100m: float,
             dp_total: float,
             density_for_erosion: float,
             overrides: CriteriaOverrides | None = None,
             mach: float | None = None,
             p_outlet: float | None = None,
             velocity_outlet: float | None = None) -> Verdict:
    """
    Bandingkan hasil hidraulik terhadap kriteria service.

    velocity_outlet: untuk gas, kecepatan di ujung line (yang tertinggi)
    dipakai sebagai nilai yang dicek, bukan kecepatan inlet.
    """
    svc = SERVICES.get(service_key)
    if svc is None:
        raise ValueError(
            "Service {!r} tidak dikenal. Lihat /api/services.".format(service_key)
        )
    ov = overrides or CriteriaOverrides()
    checks: list[Check] = []

    v_min = ov.v_min if ov.v_min is not None else svc.v_min
    v_max = ov.v_max if ov.v_max is not None else svc.v_max
    dp100_max = (ov.dp_per_100m_max if ov.dp_per_100m_max is not None
                 else svc.dp_per_100m_max)
    mach_max = ov.mach_max if ov.mach_max is not None else svc.mach_max
    ero_c = ov.erosional_c if ov.erosional_c is not None else svc.erosional_c

    # kecepatan yang dinilai: untuk compressible pakai yang terbesar
    v_eval = velocity
    v_label = "Kecepatan"
    if velocity_outlet is not None and velocity_outlet > velocity:
        v_eval = velocity_outlet
        v_label = "Kecepatan (outlet, terbesar)"

    if v_min is not None or v_max is not None:
        checks.append(_range_check(
            v_label, v_eval, v_min, v_max, "m/s",
            "{} ({})".format(svc.label, svc.source),
            low_is_warn=(svc.phase != "liquid"),
        ))

    if dp100_max is not None:
        checks.append(_range_check(
            "Pressure drop per 100 m", dp_per_100m / BAR, None, dp100_max / BAR,
            "bar/100m", svc.source,
        ))

    if ov.dp_total_max is not None:
        checks.append(_range_check(
            "Pressure drop total line", dp_total / BAR, None,
            ov.dp_total_max / BAR, "bar", "Batas dari user",
        ))

    if ero_c is not None and density_for_erosion > 0:
        v_e = 1.219888 * ero_c / math.sqrt(density_for_erosion)
        checks.append(_range_check(
            "Kecepatan vs erosional (API RP 14E, C={:.0f})".format(ero_c),
            v_eval, None, v_e, "m/s",
            "API RP 14E: Ve = C/sqrt(rho)",
        ))

    if mach_max is not None and mach is not None:
        checks.append(_range_check(
            "Mach number", mach, None, mach_max, "-",
            "{} ({})".format(svc.label, svc.source),
        ))

    if ov.p_outlet_min is not None and p_outlet is not None:
        c = _range_check("Tekanan outlet", p_outlet / BAR,
                         ov.p_outlet_min / BAR, None, "bar-a",
                         "Batas dari user")
        checks.append(c)

    if any(c.status == "FAIL" for c in checks):
        overall = "FAIL"
    elif any(c.status == "WARN" for c in checks):
        overall = "WARN"
    elif checks:
        overall = "PASS"
    else:
        overall = "N/A"
    return Verdict(overall=overall, checks=checks)


# ----------------------------------------------------------------- NPSH
@dataclass
class NpshResult:
    npsh_available_m: float
    npsh_required_m: float | None
    margin_m: float | None
    margin_ratio: float | None
    status: str
    message: str
    terms: dict

    def to_dict(self) -> dict:
        return asdict(self)


def npsh_available(p_suction_vessel_pa: float,
                   vapor_pressure_pa: float,
                   density: float,
                   static_head_m: float,
                   friction_loss_pa: float,
                   npsh_required_m: float | None = None,
                   velocity: float | None = None) -> NpshResult:
    """
    NPSHa = (P_vessel - P_vap)/(rho*g) + h_static - h_friction

    static_head_m positif bila permukaan cairan BERADA DI ATAS centreline
    pompa (flooded suction), negatif untuk suction lift.

    Head kecepatan tidak dimasukkan: definisi NPSHa dan kurva NPSHr vendor
    sama-sama mengacu ke total head di flange suction, sehingga suku
    kecepatan saling menghilangkan.
    """
    g = 9.80665
    if density <= 0:
        raise ValueError("Densitas harus > 0.")
    h_press = (p_suction_vessel_pa - vapor_pressure_pa) / (density * g)
    h_fric = friction_loss_pa / (density * g)
    npsha = h_press + static_head_m - h_fric

    terms = {
        "head_tekanan_m": h_press,
        "head_statik_m": static_head_m,
        "rugi_gesekan_m": h_fric,
        "tekanan_vessel_bara": p_suction_vessel_pa / BAR,
        "tekanan_uap_bara": vapor_pressure_pa / BAR,
        "densitas_kg_m3": density,
    }

    if npsh_required_m is None:
        return NpshResult(
            npsha, None, None, None,
            "INFO",
            "NPSHa = {:.2f} m. Masukkan NPSHr dari kurva pompa untuk "
            "menilai kecukupan margin.".format(npsha),
            terms,
        )

    margin = npsha - npsh_required_m
    ratio = npsha / npsh_required_m if npsh_required_m > 0 else float("inf")

    # Praktik lazim (Hydraulic Institute / API 610): margin minimum
    # yang lebih besar antara 1.0 m atau 10% NPSHr.
    min_margin = max(1.0, 0.10 * npsh_required_m)
    if margin < 0:
        status = "FAIL"
        msg = ("NPSHa ({:.2f} m) DI BAWAH NPSHr ({:.2f} m). Pompa akan "
               "kavitasi. Perbesar suction line, naikkan elevasi vessel, "
               "kurangi fitting, atau pilih pompa lain.".format(npsha, npsh_required_m))
    elif margin < min_margin:
        status = "WARN"
        msg = ("Margin hanya {:.2f} m; praktik lazim (Hydraulic Institute / "
               "API 610) meminta minimal {:.2f} m. Rentan kavitasi saat "
               "upset atau run-out.".format(margin, min_margin))
    else:
        status = "PASS"
        msg = ("NPSHa {:.2f} m vs NPSHr {:.2f} m, margin {:.2f} m "
               "({:.0f}%).".format(npsha, npsh_required_m, margin,
                                   (ratio - 1) * 100))

    return NpshResult(npsha, npsh_required_m, margin, ratio, status, msg, terms)
