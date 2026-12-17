"""
PSV dua-fasa / flashing - Homogeneous Equilibrium Model (HEM) numerik.

Kenapa bukan metode omega Leung/DIERS
--------------------------------------
Metode standar industri untuk sizing PSV dua-fasa adalah metode omega
(Leung, AIChE J. 32(10):1622-1634, 1986, doi:10.1002/aic.690321006),
yang jadi basis ASME/API RP 520 Part I Annex C. Metode itu TIDAK
diimplementasikan di sini karena bentuk tertutupnya (definisi omega dari
flash dua-titik P0/0.9P0, persamaan rasio tekanan kritis untuk inlet
saturated vs subcooled, kriteria transisi eta_s) ada di paper tersebut
(berbayar) dan laporan proyek DIERS (eksklusif anggota AIChE/CCPS) -
tidak dapat diverifikasi dari sumber terbuka saat modul ini ditulis.
Menulis rumus safety-critical dari ingatan tanpa bisa memeriksanya
terhadap sumber primer bukan risiko yang pantas diambil.

Pendekatan yang dipakai sebagai gantinya
------------------------------------------
Toolkit ini sudah terhubung ke CoolProp, sehingga metode omega (yang
aslinya dirancang tahun 1986 sebagai jalan pintas untuk hitungan tangan
karena properti fluida real-time belum tersedia) tidak lagi diperlukan.
Sebagai gantinya, persamaan HEM DASAR dihitung langsung secara numerik,
tanpa aproksimasi tertutup:

    G(Pt) = rho(Pt) * sqrt( -2 * integral[P1 to Pt] dP'/rho(P') )

dengan rho(P') = densitas campuran homogen pada tekanan P' di sepanjang
lintasan ISENTROPIK dari kondisi stagnasi (P1, s1), diambil langsung dari
CoolProp (termasuk di dalam dome dua-fasa). Titik tercekik (choke) dicari
dengan memaksimumkan G(Pt) terhadap Pt di rentang [P2, P1] - ini bentuk
umum dari persamaan 4.2 di banyak literatur HEM (termasuk direproduksi
di Hendrickson, Smith, D'Alessandro, Melhem, Levine, Fisher & Korelstein,
"Geometric and Thermodynamic Considerations of Saturated and Subcooled
Liquid Nozzle Flow", makalah DIERS Users Group, 2023 - salah satu
penulisnya, H.G. Fisher, adalah salah satu pendiri proyek DIERS).

Soal arah konservatisme (PENTING, dan sempat saya salah sampaikan)
---------------------------------------------------------------------
Literatur yang sama melaporkan HEM murni MEREMEHKAN fluks massa kritis
untuk kondisi inlet mendekati saturasi (efek non-equilibrium - flashing
tertunda membuat fluida sesaat lebih rapat daripada asumsi equilibrium).

Untuk SIZING LUAS ORIFICE (A = W/G*), G* yang diremehkan menghasilkan A
yang dihitung LEBIH BESAR daripada yang sebenarnya diperlukan - valve
jadi lebih besar dari kebutuhan nyata. Itu KONSERVATIF (aman) untuk soal
"apakah valve cukup kapasitas", BUKAN kebalikannya. Risiko nyata dari
potensi oversizing ini bukan soal valve tidak melindungi vessel,
melainkan CHATTER: valve yang jauh lebih besar dari aliran aktual dapat
membuka-menutup cepat karena aliran tidak cukup menahannya tetap
terbuka, merusak seat.

Ringkasnya: HEM murni adalah baseline yang AMAN untuk sizing (bukan
sekadar "indikatif dengan risiko tersembunyi"), dengan potensi valve
lebih besar/mahal daripada perlu. Untuk studi debottlenecking di mana
valve existing perlu dibuktikan cukup kapasitas (bukan mendesain baru),
metode omega DIERS yang sudah divalidasi terhadap non-equilibrium akan
memberi angka yang lebih ekonomis - tapi itu perlu sumber primer yang
terverifikasi, belum ada di modul ini.

Batasan
-------
- Fluida harus fluida murni atau campuran yang dikenal CoolProp (mode
  manual tidak didukung - HEM butuh properti di sepanjang lintasan
  tekanan, bukan satu titik).
- Tidak ada koreksi non-equilibrium (Henry-Fauske dkk). Hasilnya adalah
  batas bawah fluks kritis yang aman untuk sizing, seperti dijelaskan
  di atas.
- Tidak terhubung ke iterasi backpressure discharge line dua-fasa
  (network.py/twophase.py) seperti modul PSV vapour/liquid - backpressure
  di sini diperlakukan sebagai nilai tetap.
- Discharge coefficient Kd = 0.85 dipakai sebagai default konservatif
  untuk sizing dua-fasa homogen (nilai tipikal API 520 Part I untuk
  metode ini ketika Kd bersertifikat belum diketahui); sama seperti
  modul PSV lain, verifikasi ke datasheet vendor untuk desain akhir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

from . import relief as RL

KD_DEFAULT_TWOPHASE = 0.85


class TwoPhaseReliefError(ValueError):
    pass


def _propssi():
    try:
        from CoolProp.CoolProp import PropsSI
        return PropsSI
    except Exception as exc:                       # pragma: no cover
        raise TwoPhaseReliefError(
            "CoolProp diperlukan untuk sizing PSV dua-fasa."
        ) from exc


def _cp_name(fluid_label: str) -> str:
    from .fluid import FLUID_CATALOG
    return FLUID_CATALOG.get(fluid_label, fluid_label)


def stagnation_entropy(fluid_label: str, p1_pa: float,
                       t1_k: float | None = None,
                       quality: float | None = None) -> tuple[float, float]:
    """
    Entropi spesifik pada kondisi stagnasi, dan suhu aktualnya.

    Isi salah satu: t1_k (cairan subcooled/saturated pada suhu tertentu)
    atau quality (campuran jenuh dengan fraksi uap massa tertentu, 0-1).
    """
    PropsSI = _propssi()
    cp = _cp_name(fluid_label)
    try:
        pc = PropsSI("Pcrit", cp)
    except Exception as exc:
        raise TwoPhaseReliefError(
            "Tekanan kritis {} tidak tersedia di CoolProp: {}".format(
                fluid_label, exc)) from exc
    if p1_pa >= pc:
        raise TwoPhaseReliefError(
            "Tekanan relieving ({:.4g} bar-a) >= tekanan kritis {} "
            "({:.4g} bar-a). Di atas titik kritis tidak ada transisi fasa "
            "diskret - model HEM dua-fasa tidak berlaku. Gunakan sizing "
            "gas/uap fasa tunggal.".format(p1_pa / 1e5, fluid_label, pc / 1e5)
        )

    try:
        if quality is not None:
            if not (0.0 <= quality <= 1.0):
                raise TwoPhaseReliefError(
                    "Kualitas uap inlet harus di rentang [0, 1].")
            s1 = PropsSI("S", "P", p1_pa, "Q", quality, cp)
            t1 = PropsSI("T", "P", p1_pa, "Q", quality, cp)
        else:
            if t1_k is None:
                raise TwoPhaseReliefError(
                    "Isi suhu relieving atau kualitas uap inlet.")
            s1 = PropsSI("S", "P", p1_pa, "T", t1_k, cp)
            t1 = t1_k
    except TwoPhaseReliefError:
        raise
    except Exception as exc:
        raise TwoPhaseReliefError(
            "CoolProp gagal menghitung kondisi stagnasi {} pada "
            "{:.4g} bar-a: {}".format(fluid_label, p1_pa / 1e5, exc)
        ) from exc
    return s1, t1


def _density_along_isentrope(fluid_label: str, p_pa: float,
                             s1: float) -> float:
    PropsSI = _propssi()
    cp = _cp_name(fluid_label)
    try:
        return float(PropsSI("D", "P", p_pa, "S", s1, cp))
    except Exception as exc:
        raise TwoPhaseReliefError(
            "CoolProp gagal menghitung densitas {} pada {:.4g} bar-a "
            "sepanjang lintasan isentropik: {}".format(
                fluid_label, p_pa / 1e5, exc)
        ) from exc


@dataclass
class HemResult:
    mass_flux_kg_s_m2: float          # G*
    choke_pressure_pa: float
    choked: bool
    inlet_density_kg_m3: float
    choke_density_kg_m3: float
    pressure_ratio_at_choke: float    # P_choke / P1
    n_points: int
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def hem_critical_flux(fluid_label: str,
                      p1_pa: float,
                      p2_pa: float,
                      s1: float,
                      n_points: int = 400) -> HemResult:
    """
    Fluks massa kritis (atau terbatas backpressure) via HEM numerik.

    Menghitung G(Pt) pada grid tekanan dari P1 ke P2 sepanjang isentrop
    s1, lalu mengambil nilai maksimumnya - itulah kondisi tercekik bila
    maksimumnya jatuh di titik interior (bukan di P2).
    """
    if p2_pa <= 0:
        raise TwoPhaseReliefError("Tekanan hilir (backpressure) harus > 0.")
    if p2_pa >= p1_pa:
        raise TwoPhaseReliefError(
            "Tekanan hilir ({:.4g} bar-a) harus lebih kecil daripada "
            "tekanan relieving ({:.4g} bar-a).".format(
                p2_pa / 1e5, p1_pa / 1e5))
    if n_points < 20:
        raise TwoPhaseReliefError("n_points minimal 20 untuk akurasi memadai.")

    warns: list[str] = []
    ps = [p1_pa - (p1_pa - p2_pa) * i / (n_points - 1)
          for i in range(n_points)]
    rhos = [_density_along_isentrope(fluid_label, p, s1) for p in ps]

    if any(r <= 0 for r in rhos):
        raise TwoPhaseReliefError(
            "CoolProp mengembalikan densitas non-fisik di sepanjang "
            "lintasan - periksa kondisi inlet.")

    inv_rho = [1.0 / r for r in rhos]
    cum = [0.0]
    for i in range(1, n_points):
        dp = ps[i - 1] - ps[i]              # positif, tekanan menurun
        cum.append(cum[-1] + 0.5 * (inv_rho[i - 1] + inv_rho[i]) * dp)

    g_list = [rhos[i] * math.sqrt(max(2.0 * cum[i], 0.0))
              for i in range(n_points)]

    i_star = max(range(n_points), key=lambda i: g_list[i])
    g_star = g_list[i_star]
    p_star = ps[i_star]
    choked = i_star < n_points - 1

    if not choked:
        warns.append(
            "Aliran TIDAK tercekik pada rentang tekanan yang diberikan - "
            "fluks massa naik terus sampai P2. Fluks kritis sebenarnya "
            "(bila backpressure diturunkan lebih jauh) bisa lebih tinggi; "
            "hasil di sini adalah fluks pada backpressure yang diberikan, "
            "bukan batas tercekik mutlak."
        )
    if i_star <= 2:
        warns.append(
            "Titik maksimum fluks berada sangat dekat kondisi stagnasi "
            "(indeks grid {}/{}). Periksa apakah tekanan relieving dan "
            "backpressure masuk akal - hasil mungkin tidak "
            "bermakna.".format(i_star, n_points - 1)
        )

    return HemResult(
        mass_flux_kg_s_m2=g_star,
        choke_pressure_pa=p_star,
        choked=choked,
        inlet_density_kg_m3=rhos[0],
        choke_density_kg_m3=rhos[i_star],
        pressure_ratio_at_choke=p_star / p1_pa,
        n_points=n_points,
        warnings=warns,
    )


def check_grid_convergence(fluid_label: str, p1_pa: float, p2_pa: float,
                           s1: float, n_points: int = 400,
                           tol_pct: float = 0.5) -> tuple[bool, float]:
    """Bandingkan G* pada n_points vs 2x lipat; True bila selisih < tol_pct%."""
    g1 = hem_critical_flux(fluid_label, p1_pa, p2_pa, s1, n_points).mass_flux_kg_s_m2
    g2 = hem_critical_flux(fluid_label, p1_pa, p2_pa, s1, n_points * 2).mass_flux_kg_s_m2
    if g1 <= 0:
        return False, float("inf")
    diff_pct = abs(g2 - g1) / g1 * 100.0
    return diff_pct < tol_pct, diff_pct


@dataclass
class TwoPhaseReliefResult:
    fluid: str
    p1_pa: float
    p2_pa: float
    t1_k: float
    inlet_quality: float | None
    required_flow_kg_s: float

    hem: HemResult
    kd: float
    area_required_mm2: float

    orifice: str | None
    orifice_area_mm2: float | None
    orifice_typical_size: str | None
    rated_flow_kg_s: float | None
    utilisation_pct: float | None

    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["hem"] = self.hem.to_dict()
        return d


def size_twophase(fluid_label: str,
                  mass_flow_kg_s: float,
                  p1_pa: float,
                  p2_pa: float,
                  t1_k: float | None = None,
                  quality: float | None = None,
                  kd: float | None = None,
                  allowed_orifices: list[str] | None = None,
                  n_points: int = 400,
                  check_convergence: bool = True) -> TwoPhaseReliefResult:
    if mass_flow_kg_s <= 0:
        raise TwoPhaseReliefError("Laju massa harus > 0.")

    warns: list[str] = []
    kd_eff = kd if kd is not None else KD_DEFAULT_TWOPHASE

    s1, t1 = stagnation_entropy(fluid_label, p1_pa, t1_k, quality)
    hem = hem_critical_flux(fluid_label, p1_pa, p2_pa, s1, n_points)
    warns.extend(hem.warnings)

    if check_convergence:
        ok, diff_pct = check_grid_convergence(fluid_label, p1_pa, p2_pa, s1,
                                              n_points)
        if not ok:
            warns.append(
                "Integrasi numerik belum konvergen penuh: G* berubah "
                "{:.2f}% saat jumlah titik grid digandakan. Hasil masih "
                "dipakai, tetapi pertimbangkan menaikkan n_points bila "
                "presisi tinggi diperlukan.".format(diff_pct)
            )

    g_eff = hem.mass_flux_kg_s_m2 * kd_eff
    if g_eff <= 0:
        raise TwoPhaseReliefError("Fluks massa efektif nol - periksa input.")
    area_m2 = mass_flow_kg_s / g_eff
    area_mm2 = area_m2 * 1e6

    letter, o_area = RL.select_orifice(area_mm2, allowed_orifices)
    rated = util = None
    if o_area:
        rated = (o_area / 1e6) * g_eff
        util = area_mm2 / o_area * 100.0

    return TwoPhaseReliefResult(
        fluid=fluid_label, p1_pa=p1_pa, p2_pa=p2_pa, t1_k=t1,
        inlet_quality=quality, required_flow_kg_s=mass_flow_kg_s,
        hem=hem, kd=kd_eff, area_required_mm2=area_mm2,
        orifice=letter, orifice_area_mm2=o_area,
        orifice_typical_size=RL.API526_TYPICAL_SIZES.get(letter or ""),
        rated_flow_kg_s=rated, utilisation_pct=util,
        warnings=warns,
    )
