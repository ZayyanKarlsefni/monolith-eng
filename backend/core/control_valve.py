"""
Control valve sizing - IEC 60534-2-1.

Pendekatan perhitungan
----------------------
Sama seperti modul PSV: dihitung dari DEFINISI Kv, bukan dari konstanta
bersatuan N1/N2/N6 yang ada di teks standar.

Kv didefinisikan sebagai laju air (rho = 1000 kg/m3) dalam m3/h pada beda
tekanan 1 bar. Dari definisi itu saja:

    Q[m3/h] = Kv * sqrt(dP[bar] / SG)

yang dalam SI murni menjadi satu konstanta tunggal:

    Q[m3/s] = (Kv/36000) * sqrt(dP[Pa] / rho)
    W[kg/s] = (Kv/36000) * sqrt(dP[Pa] * rho)        <- bentuk massa

Untuk gas, IEC mengalikan bentuk yang sama dengan faktor ekspansi Y:

    W[kg/s] = (Kv/36000) * Y * sqrt(dP[Pa] * rho1)

Dengan cara ini tidak ada konstanta bersatuan yang bisa salah dipakai, dan
hasilnya persis konsisten dengan definisi Kv. Cv dilaporkan sebagai
Cv = 1.156 * Kv.

Faktor koreksi
--------------
FL  faktor pemulihan tekanan cairan; menentukan kapan aliran tercekik
xT  rasio beda tekanan saat tercekik untuk gas
Fd  faktor gaya jet, dipakai pada bilangan Reynolds valve
Ff  rasio tekanan kritis cairan = 0.96 - 0.28*sqrt(Pv/Pc)
Fp  faktor geometri perpipaan bila valve lebih kecil daripada pipa
Y   faktor ekspansi gas = 1 - x/(3*Fgamma*xT), dibatasi minimum 2/3

CATATAN PENTING
---------------
FL, xT, dan Fd bergantung pada JENIS dan MEREK valve. Nilai bawaan di
modul ini adalah nilai tipikal yang lazim dipublikasikan; untuk desain,
ambil dari datasheet vendor. Prediksi kebisingan (IEC 60534-8-3/8-4) TIDAK
termasuk - modul hanya menyaring dengan kecepatan keluar valve.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

CV_PER_KV = 1.156          # Cv = 1.156 * Kv
KV_TO_SI = 1.0 / 36000.0   # Q[m3/s] = Kv*KV_TO_SI*sqrt(dP[Pa]/rho)


class ControlValveError(ValueError):
    pass


# ------------------------------------------------------- jenis valve
@dataclass(frozen=True)
class ValveStyle:
    key: str
    label: str
    fl: float
    xt: float
    fd: float
    note: str = ""


VALVE_STYLES: dict[str, ValveStyle] = {s.key: s for s in [
    ValveStyle("globe_parabolic_open", "Globe single-port, parabolic plug, flow-to-open",
               0.90, 0.72, 0.46, "Pilihan default untuk kebanyakan service proses"),
    ValveStyle("globe_parabolic_close", "Globe single-port, parabolic plug, flow-to-close",
               0.80, 0.55, 1.00, "Pemulihan tekanan lebih tinggi - lebih rentan kavitasi"),
    ValveStyle("globe_cage_open", "Globe cage-guided, flow-to-open",
               0.90, 0.75, 0.48, "Trim cage; baik untuk dP tinggi"),
    ValveStyle("globe_cage_close", "Globe cage-guided, flow-to-close",
               0.80, 0.70, 0.41),
    ValveStyle("globe_double_port", "Globe double-port", 0.85, 0.70, 0.32),
    ValveStyle("angle_open", "Angle valve, flow-to-open", 0.90, 0.72, 0.46,
               "Lazim untuk service erosif dan flashing"),
    ValveStyle("butterfly_60", "Butterfly swing-through, 60 derajat",
               0.68, 0.38, 0.57, "Pemulihan tekanan tinggi - cek kavitasi"),
    ValveStyle("butterfly_90", "Butterfly swing-through, 90 derajat",
               0.55, 0.20, 0.50,
               "xT sangat rendah: gas tercekik pada dP kecil sekalipun"),
    ValveStyle("butterfly_fluted_70", "Butterfly fluted vane, 70 derajat",
               0.67, 0.38, 0.30),
    ValveStyle("ball_segmented", "Ball valve segmented", 0.60, 0.30, 0.98),
    ValveStyle("ball_full_70", "Ball valve full bore, 70 derajat",
               0.74, 0.42, 0.99),
    ValveStyle("eccentric_plug_open", "Eccentric rotary plug, flow-to-open",
               0.85, 0.68, 0.42),
]}

CHARACTERISTICS = {
    "linear": "Linear",
    "equal_percentage": "Equal percentage (R = 50)",
    "quick_opening": "Quick opening",
}


def list_styles() -> list[dict]:
    return [asdict(s) for s in VALVE_STYLES.values()]


def get_style(key: str) -> ValveStyle:
    s = VALVE_STYLES.get((key or "").strip())
    if s is None:
        raise ControlValveError(
            "Jenis valve {!r} tidak dikenal. Lihat /api/cv/meta.".format(key))
    return s


# ------------------------------------------------------ faktor dasar
def ff_factor(pv_pa: float, pc_pa: float) -> float:
    """Rasio tekanan kritis cairan, Ff = 0.96 - 0.28*sqrt(Pv/Pc)."""
    if pc_pa <= 0 or pv_pa <= 0:
        return 0.96
    r = min(max(pv_pa / pc_pa, 0.0), 1.0)
    return 0.96 - 0.28 * math.sqrt(r)


def expansion_factor(x: float, gamma: float, xt: float) -> tuple[float, float, bool]:
    """
    Faktor ekspansi gas Y.

        Fgamma = gamma / 1.40
        Y = 1 - x / (3 * Fgamma * xT),  dibatasi minimum 2/3

    Return (Y, x_choked, choked).
    """
    if xt <= 0:
        raise ControlValveError("xT harus > 0.")
    f_gamma = gamma / 1.40
    x_choked = f_gamma * xt
    choked = x >= x_choked
    x_eff = min(x, x_choked)
    y = 1.0 - x_eff / (3.0 * x_choked)
    return max(y, 2.0 / 3.0), x_choked, choked


def piping_geometry_factor(kv: float, d_valve_mm: float,
                           d_pipe_in_mm: float,
                           d_pipe_out_mm: float | None = None
                           ) -> tuple[float, float]:
    """
    Faktor geometri perpipaan Fp untuk valve yang lebih kecil daripada pipa.

    Diturunkan langsung: rugi reducer/expander ditambahkan seri terhadap
    rugi valve, lalu Kv efektif dibandingkan Kv valve.

        K1  = 0.5*(1 - (d/D1)^2)^2      reducer masuk
        K2  = 1.0*(1 - (d/D2)^2)^2      expander keluar
        Fp  = 1 / sqrt(1 + 625.4 * sumK * (Kv/d^2)^2)      d dalam mm

    Konstanta 625.4 = 8e12/(pi^2 * 36000^2) dan bukan angka hafalan -
    diturunkan dari definisi Kv, lihat uji regresi.
    """
    if d_valve_mm <= 0:
        raise ControlValveError("Diameter valve harus > 0.")
    d_out = d_pipe_out_mm if d_pipe_out_mm else d_pipe_in_mm
    if d_pipe_in_mm < d_valve_mm - 1e-9 or d_out < d_valve_mm - 1e-9:
        raise ControlValveError(
            "Diameter pipa tidak boleh lebih kecil daripada diameter valve.")
    if abs(d_pipe_in_mm - d_valve_mm) < 1e-9 and abs(d_out - d_valve_mm) < 1e-9:
        return 1.0, 0.0

    b1 = (d_valve_mm / d_pipe_in_mm) ** 2
    b2 = (d_valve_mm / d_out) ** 2
    k1 = 0.5 * (1.0 - b1) ** 2
    k2 = 1.0 * (1.0 - b2) ** 2
    # Suku Bernoulli saling meniadakan bila pipa masuk dan keluar sama besar
    kb1 = 1.0 - b1 ** 2
    kb2 = 1.0 - b2 ** 2
    sum_k = k1 + k2 + kb1 - kb2

    const = 8e12 / (math.pi ** 2 * 36000.0 ** 2)
    denom = 1.0 + const * sum_k * (kv / d_valve_mm ** 2) ** 2
    if denom <= 0:
        return 1.0, sum_k
    return 1.0 / math.sqrt(denom), sum_k


def equivalent_flow_area(kv: float) -> float:
    """
    Luas lintasan aliran ekuivalen (m2) dari Kv.

    Diturunkan dengan menyamakan definisi Kv terhadap persamaan orifice
    ideal (Cd = 1):

        Q = (Kv/36000)*sqrt(dP/rho)        definisi Kv
        Q = A*sqrt(2*dP/rho)               orifice ideal
        ->  A = Kv / (36000*sqrt(2)) = Kv / 50911
    """
    if kv <= 0:
        return 0.0
    return kv / (36000.0 * math.sqrt(2.0))


def valve_reynolds(q_m3s: float, kv: float, fd: float,
                   kinematic_viscosity: float) -> float:
    """
    Bilangan Reynolds pada lintasan aliran valve, untuk menilai apakah
    aliran masih turbulen penuh.

    PERKIRAAN, bukan bentuk persis Rev di IEC 60534-2-1: dihitung sebagai
    Reynolds pada luas aliran ekuivalen yang diturunkan dari Kv, dengan
    diameter hidraulik dikalikan Fd untuk mewakili lintasan yang terbagi
    menjadi beberapa jet.

        A_eq = Kv/50911,  d_eq = sqrt(4*A_eq/pi),  v = Q/A_eq
        Re   = v * (Fd*d_eq) / nu

    Dipakai hanya sebagai ambang penyaring (Re < 10000 -> peringatan),
    bukan untuk menghitung faktor FR. Lihat apply_fr() soal kenapa FR
    tidak dihitung sendiri oleh modul ini.
    """
    if kinematic_viscosity <= 0 or kv <= 0 or q_m3s <= 0:
        return float("inf")
    a_eq = equivalent_flow_area(kv)
    d_eq = math.sqrt(4.0 * a_eq / math.pi)
    v = q_m3s / a_eq
    return v * max(fd, 1e-6) * d_eq / kinematic_viscosity


RE_TURBULENT_MIN = 10000.0


def apply_fr(kv_turbulent: float, fr: float) -> float:
    """
    Terapkan faktor bilangan Reynolds: Kv_dibutuhkan = Kv_turbulen / FR.

    FR <= 1 pada aliran belum turbulen penuh, sehingga Kv yang dibutuhkan
    NAIK - valve harus lebih besar untuk fluida kental. Inilah sebabnya
    melaporkan nilai turbulen begitu saja bersifat TIDAK konservatif
    (valve jadi kekecilan).

    NILAI FR TIDAK DIHITUNG DI SINI, dan itu disengaja. FR di
    IEC 60534-2-1 dibaca dari kurva empiris (Gambar B.1) yang berbeda
    untuk trim penuh dan trim kecil, dan bentuk persis bilangan Reynolds
    valve Rev di standar itu memakai konstanta bersatuan N2/N4 yang tidak
    dapat saya verifikasi dari sumber terbuka - standarnya berbayar.
    Mendigitasi kurva dari ingatan untuk perhitungan sizing bukan risiko
    yang pantas diambil; ini sikap yang sama dengan penolakan metode omega
    Leung/DIERS di modul PSV.

    Yang dilakukan modul: menerima FR dari Anda (kurva vendor atau salinan
    standar Anda sendiri) lalu mengerjakan aritmetikanya dengan benar, dan
    menolak diam-diam melaporkan angka turbulen sebagai kalau-kalau valid.
    """
    if not (0.0 < fr <= 1.0):
        raise ControlValveError(
            "FR harus di rentang (0, 1]. FR > 1 tidak punya makna fisis: "
            "efek kekentalan hanya bisa mengurangi kapasitas, tidak "
            "menambah. Dapat {!r}.".format(fr))
    return kv_turbulent / fr


# --------------------------------------------------------------- hasil
@dataclass
class CaseResult:
    name: str
    flow_kg_s: float
    flow_m3s: float
    p1_pa: float
    p2_pa: float
    dp_pa: float
    dp_effective_pa: float

    kv: float
    cv: float
    fp: float
    sum_k: float
    fl: float
    xt: float
    ff: float | None
    y: float | None
    x: float | None
    x_choked: float | None
    sigma: float | None            # indeks kavitasi (cairan)

    choked: bool
    flashing: bool
    cavitation_risk: str           # "none" | "incipient" | "severe" | "flashing"
    reynolds: float | None
    outlet_velocity: float | None
    outlet_mach: float | None

    opening_pct: float | None
    kv_turbulent: float | None = None   # Kv sebelum koreksi FR
    fr: float | None = None             # FR yang dipakai (dari user)
    fr_needed: bool = False             # Rev < 10000 dan FR belum diisi
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------- cairan
def size_liquid(q_m3s: float,
                density: float,
                p1_pa: float,
                p2_pa: float,
                pv_pa: float | None,
                pc_pa: float | None,
                style: ValveStyle,
                fl_override: float | None = None,
                kc: float | None = None,
                d_valve_mm: float | None = None,
                d_pipe_mm: float | None = None,
                kinematic_viscosity: float | None = None,
                fd_override: float | None = None,
                fr: float | None = None) -> dict:
    """
    Sizing cairan menurut IEC 60534-2-1, termasuk deteksi tercekik,
    flashing, dan risiko kavitasi.
    """
    if q_m3s <= 0:
        raise ControlValveError("Laju aliran harus > 0.")
    if density <= 0:
        raise ControlValveError("Densitas harus > 0.")
    dp = p1_pa - p2_pa
    if dp <= 0:
        raise ControlValveError(
            "Tekanan hulu harus lebih besar daripada tekanan hilir "
            "(dP = {:.4g} Pa).".format(dp))

    fl = fl_override if fl_override is not None else style.fl
    if not (0 < fl <= 1.0):
        raise ControlValveError("FL harus di rentang (0, 1].")

    warns: list[str] = []
    ff = ff_factor(pv_pa or 0.0, pc_pa or 0.0) if pv_pa else None

    # --- tercekik / flashing
    choked = False
    dp_eff = dp
    if pv_pa:
        dp_choked = fl ** 2 * (p1_pa - ff * pv_pa)
        if dp >= dp_choked:
            choked = True
            dp_eff = max(dp_choked, 1.0)
            warns.append(
                "Aliran TERCEKIK: dP {:.4g} bar melampaui dP tercekik "
                "{:.4g} bar. Menaikkan dP tidak menambah aliran; Kv dihitung "
                "dengan dP tercekik.".format(dp / 1e5, dp_choked / 1e5))
    else:
        dp_choked = None
        warns.append(
            "Tekanan uap tidak tersedia, sehingga tercekik, kavitasi, dan "
            "flashing TIDAK diperiksa. Masukkan tekanan uap untuk service "
            "yang mendekati titik didihnya.")

    flashing = bool(pv_pa and p2_pa < pv_pa)
    sigma = ((p1_pa - pv_pa) / dp) if (pv_pa and dp > 0) else None

    # --- risiko kavitasi
    risk = "none"
    if flashing:
        risk = "flashing"
        warns.append(
            "FLASHING: tekanan hilir {:.4g} bar-a di bawah tekanan uap "
            "{:.4g} bar-a. Sebagian cairan menguap permanen di hilir valve - "
            "butuh trim tahan erosi, body angle valve, dan pipa hilir yang "
            "diperbesar.".format(p2_pa / 1e5, pv_pa / 1e5))
    elif pv_pa:
        kc_eff = kc if kc is not None else 0.7 * fl ** 2
        dp_incipient = kc_eff * (p1_pa - pv_pa)
        if choked:
            risk = "severe"
            warns.append(
                "KAVITASI BERAT: aliran tercekik tetapi tidak flashing. "
                "Gelembung uap pecah di hilir valve dan merusak trim serta "
                "body. Pakai trim anti-kavitasi bertingkat, atau bagi "
                "penurunan tekanan ke beberapa valve/orifice.")
        elif dp > dp_incipient:
            risk = "incipient"
            warns.append(
                "Kavitasi awal: dP {:.4g} bar melampaui ambang Kc*(P1-Pv) = "
                "{:.4g} bar (Kc = {:.3f}). Kebisingan dan keausan trim akan "
                "meningkat. Kc bergantung merek - konfirmasi ke vendor."
                .format(dp / 1e5, dp_incipient / 1e5, kc_eff))

    # --- Kv, dengan iterasi bila ada Fp
    kv = q_m3s / (KV_TO_SI * math.sqrt(dp_eff / density))
    fp, sum_k = 1.0, 0.0
    if d_valve_mm and d_pipe_mm:
        for _ in range(50):
            fp, sum_k = piping_geometry_factor(kv, d_valve_mm, d_pipe_mm)
            kv_new = q_m3s / (KV_TO_SI * fp * math.sqrt(dp_eff / density))
            if abs(kv_new - kv) < 1e-12:
                kv = kv_new
                break
            kv = kv_new
        if fp < 0.98:
            warns.append(
                "Fp = {:.4f}: valve jauh lebih kecil daripada pipa, sehingga "
                "reducer dan expander menyerap sebagian dP. Kv yang "
                "dibutuhkan naik {:.1f}%.".format(fp, (1.0 / fp - 1.0) * 100))

    # --- Reynolds valve dan koreksi FR
    re = None
    kv_turbulent = kv
    fr_applied = None
    fr_needed = False
    if kinematic_viscosity:
        fd = fd_override if fd_override is not None else style.fd
        re = valve_reynolds(q_m3s, kv, fd, kinematic_viscosity)
        if re < RE_TURBULENT_MIN:
            fr_needed = True

    if fr is not None:
        kv = apply_fr(kv_turbulent, fr)
        fr_applied = fr
        warns.append(
            "FR = {:.3f} diterapkan: Kv dibutuhkan naik dari {:.4g} menjadi "
            "{:.4g} ({:+.1f}%). Nilai FR ini berasal dari Anda - modul tidak "
            "menghitungnya sendiri.".format(
                fr, kv_turbulent, kv, (kv / kv_turbulent - 1.0) * 100.0))
        if not fr_needed and re is not None:
            warns.append(
                "Catatan: Reynolds valve {:.0f} sudah turbulen penuh, "
                "biasanya FR = 1 di rentang ini.".format(re))
    elif fr_needed:
        warns.append(
            "Reynolds valve {:.0f} < {:.0f}: aliran belum turbulen penuh. "
            "Kv di atas adalah nilai TURBULEN dan TERLALU KECIL untuk "
            "kondisi ini - memakainya apa adanya akan membuat valve "
            "kekecilan. IEC 60534-2-1 menuntut Kv dibagi FR (FR <= 1). "
            "Modul tidak menghitung FR sendiri karena kurvanya berbayar dan "
            "tidak dapat diverifikasi; isi FR dari kurva vendor atau salinan "
            "standar Anda agar koreksinya diterapkan.".format(
                re, RE_TURBULENT_MIN))

    return {
        "kv": kv, "kv_turbulent": kv_turbulent,
        "fr": fr_applied, "fr_needed": fr_needed,
        "fp": fp, "sum_k": sum_k, "fl": fl, "ff": ff,
        "dp_effective_pa": dp_eff, "choked": choked, "flashing": flashing,
        "sigma": sigma, "cavitation_risk": risk, "reynolds": re,
        "dp_choked_pa": dp_choked, "warnings": warns,
    }


# ------------------------------------------------------------ gas
def size_gas(w_kg_s: float,
             density1: float,
             p1_pa: float,
             p2_pa: float,
             gamma: float,
             style: ValveStyle,
             xt_override: float | None = None,
             d_valve_mm: float | None = None,
             d_pipe_mm: float | None = None) -> dict:
    """Sizing gas/uap menurut IEC 60534-2-1 dengan faktor ekspansi Y."""
    if w_kg_s <= 0:
        raise ControlValveError("Laju massa harus > 0.")
    if p1_pa <= 0 or density1 <= 0:
        raise ControlValveError("Tekanan hulu dan densitas harus > 0.")
    dp = p1_pa - p2_pa
    if dp <= 0:
        raise ControlValveError(
            "Tekanan hulu harus lebih besar daripada tekanan hilir.")

    xt = xt_override if xt_override is not None else style.xt
    x = dp / p1_pa
    y, x_choked, choked = expansion_factor(x, gamma, xt)
    dp_eff = min(x, x_choked) * p1_pa

    warns: list[str] = []
    if choked:
        warns.append(
            "Aliran TERCEKIK: x = {:.4f} melampaui Fgamma*xT = {:.4f}. "
            "Menurunkan tekanan hilir tidak menambah aliran. Kebisingan "
            "aerodinamik biasanya tinggi di kondisi ini - pertimbangkan trim "
            "multi-stage atau diffuser hilir.".format(x, x_choked))

    kv = w_kg_s / (KV_TO_SI * y * math.sqrt(dp_eff * density1))
    fp, sum_k = 1.0, 0.0
    if d_valve_mm and d_pipe_mm:
        for _ in range(50):
            fp, sum_k = piping_geometry_factor(kv, d_valve_mm, d_pipe_mm)
            kv_new = w_kg_s / (KV_TO_SI * fp * y * math.sqrt(dp_eff * density1))
            if abs(kv_new - kv) < 1e-12:
                kv = kv_new
                break
            kv = kv_new
        if fp < 0.98:
            warns.append(
                "Fp = {:.4f}: reducer dan expander menyerap sebagian dP; "
                "Kv naik {:.1f}%.".format(fp, (1.0 / fp - 1.0) * 100))

    return {
        "kv": kv, "fp": fp, "sum_k": sum_k, "xt": xt, "y": y, "x": x,
        "x_choked": x_choked, "choked": choked, "dp_effective_pa": dp_eff,
        "warnings": warns,
    }


# --------------------------------------------------------- bukaan valve
def opening_percent(kv_required: float, kv_rated: float,
                    characteristic: str = "equal_percentage",
                    rangeability: float = 50.0) -> float | None:
    """
    Perkiraan bukaan valve, sebagai persen travel.

    linear            : Kv/Kv_rated = h
    equal percentage  : Kv/Kv_rated = R^(h-1)
    quick opening     : Kv/Kv_rated = sqrt(h)  (pendekatan)
    """
    if kv_rated <= 0 or kv_required <= 0:
        return None
    ratio = kv_required / kv_rated
    if ratio > 1.0:
        return 100.0 * ratio          # >100% = valve terlalu kecil
    c = (characteristic or "equal_percentage").strip().lower()
    if c == "linear":
        h = ratio
    elif c == "quick_opening":
        h = ratio ** 2
    else:
        if rangeability <= 1.0:
            raise ControlValveError("Rangeability harus > 1.")
        h = 1.0 + math.log(ratio) / math.log(rangeability)
    return max(min(h, 10.0), -1.0) * 100.0


def assess_opening(cases: list[CaseResult],
                   kv_rated: float | None) -> list[dict]:
    """
    Periksa bukaan pada tiap kasus terhadap praktik lazim:
    kasus minimum >= 10%, kasus maksimum <= 80%, normal 20-80%.
    """
    checks: list[dict] = []
    if kv_rated is None:
        checks.append({
            "name": "Bukaan valve", "status": "INFO",
            "message": ("Kv rated valve belum diisi, sehingga persen bukaan "
                        "dan rangeability tidak dinilai. Isi Kv rated dari "
                        "datasheet vendor."),
        })
        return checks

    for c in cases:
        if c.opening_pct is None:
            continue
        o = c.opening_pct
        if o > 100.0:
            st, msg = "FAIL", ("Butuh {:.0f}% bukaan - Kv yang dibutuhkan "
                               "melebihi Kv rated valve. Valve terlalu "
                               "kecil.".format(o))
        elif o > 90.0:
            st, msg = "FAIL", ("Bukaan {:.1f}% - hampir mentok. Tidak ada "
                               "cadangan untuk gangguan proses.".format(o))
        elif o > 80.0:
            st, msg = "WARN", ("Bukaan {:.1f}% - di atas praktik lazim 80% "
                               "untuk kasus maksimum.".format(o))
        elif o < 10.0:
            st, msg = "FAIL", ("Bukaan {:.1f}% - terlalu menutup. Kontrol "
                               "menjadi tidak stabil dan trim cepat aus "
                               "akibat kecepatan tinggi di celah "
                               "sempit.".format(o))
        elif o < 20.0:
            st, msg = "WARN", ("Bukaan {:.1f}% - di bawah praktik lazim 20%; "
                               "kontrol pada laju rendah bisa kasar.".format(o))
        else:
            st, msg = "PASS", "Bukaan {:.1f}% berada di rentang kerja yang baik.".format(o)
        checks.append({"name": "Bukaan - kasus {}".format(c.name),
                       "status": st, "message": msg, "value": o})

    valid = [c.opening_pct for c in cases if c.opening_pct is not None]
    if len(valid) >= 2:
        span = max(valid) - min(valid)
        if span < 10.0:
            checks.append({
                "name": "Rentang kerja", "status": "WARN",
                "message": ("Selisih bukaan antara kasus minimum dan maksimum "
                            "hanya {:.1f}% travel. Valve bekerja di rentang "
                            "sangat sempit - kontrolnya akan sensitif "
                            "berlebihan.".format(span)),
            })
    return checks
