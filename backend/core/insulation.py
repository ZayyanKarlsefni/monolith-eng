"""
Rugi panas dan suhu permukaan pipa terinsulasi - murni SI, tanpa schema.

Model: tahanan termal seri radial pada silinder, steady state.

    R_pipa     = ln(r2/r1) / (2 pi k_pipa)
    R_insulasi = ln(r3/r2) / (2 pi k_ins)
    R_permukaan= 1 / (2 pi r3 (h_konveksi + h_radiasi))

    q' = (T_fluida - T_ambien) / sum(R)          [W per meter]
    T_permukaan = T_ambien + q' * R_permukaan

Bentuk ln(r2/r1)/(2 pi k) DAPAT DITURUNKAN SENDIRI dari hukum Fourier dalam
koordinat silinder, dan tes modul ini memverifikasinya dengan integrasi
numerik - bukan dengan mempercayai rumus hafalan.

Radiasi juga turunan langsung Stefan-Boltzmann yang dilinearkan:

    h_rad = eps * sigma * (Ts^2 + Ta^2) * (Ts + Ta)

yang identik dengan eps*sigma*(Ts^4 - Ta^4)/(Ts - Ta) - dapat diperiksa
secara aljabar, dan tes memang memeriksanya.

SATU-SATUNYA bagian empiris: koefisien konveksi alami permukaan luar.
Lihat natural_convection_h() untuk sumber dan status verifikasinya.

Karena T_permukaan mempengaruhi h (konveksi maupun radiasi) dan h balik
mempengaruhi T_permukaan, penyelesaiannya iteratif.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

SIGMA = 5.670374419e-8          # Stefan-Boltzmann, W/m2K4 (CODATA)
G_ACC = 9.80665

# Batas sentuh personel yang lazim dipakai untuk permukaan logam. Nilai
# praktik, bukan turunan - karena itu bisa diubah pemakai.
DEFAULT_TOUCH_LIMIT_C = 60.0

# Rentang suhu yang lazim disebut sebagai zona risiko corrosion under
# insulation untuk baja karbon. Nilai praktik industri.
CUI_RANGE_C = (-4.0, 175.0)


class InsulationError(ValueError):
    pass


def cylindrical_resistance(r_in_m: float, r_out_m: float,
                           conductivity: float) -> float:
    """
    Tahanan konduksi radial per meter panjang: ln(r_out/r_in) / (2 pi k).

    Turunan dari hukum Fourier q = -k A dT/dr dengan A = 2 pi r L.
    """
    if r_in_m <= 0 or r_out_m <= 0:
        raise InsulationError("Jari-jari harus > 0.")
    if r_out_m <= r_in_m:
        raise InsulationError(
            "Jari-jari luar ({:.4g} m) harus lebih besar dari jari-jari "
            "dalam ({:.4g} m).".format(r_out_m, r_in_m))
    if conductivity <= 0:
        raise InsulationError("Konduktivitas termal harus > 0.")
    return math.log(r_out_m / r_in_m) / (2.0 * math.pi * conductivity)


def radiation_h(surface_c: float, ambient_c: float,
                emissivity: float) -> float:
    """
    Koefisien radiasi terlinearkan, W/m2K.

    h_rad = eps sigma (Ts^2 + Ta^2)(Ts + Ta), identik secara aljabar dengan
    eps sigma (Ts^4 - Ta^4) / (Ts - Ta). Suhu dalam kelvin.
    """
    if not (0.0 < emissivity <= 1.0):
        raise InsulationError("Emisivitas harus di rentang (0, 1].")
    ts = surface_c + 273.15
    ta = ambient_c + 273.15
    if ts <= 0 or ta <= 0:
        raise InsulationError("Suhu absolut harus > 0 K.")
    return emissivity * SIGMA * (ts * ts + ta * ta) * (ts + ta)


NATURAL_CONVECTION_SOURCE = (
    "Churchill, S.W. & Chu, H.H.S. (1975), 'Correlating equations for "
    "laminar and turbulent free convection from a horizontal cylinder', "
    "Int. J. Heat Mass Transfer 18(9):1049-1053, "
    "doi:10.1016/0017-9310(75)90222-7"
)
NATURAL_CONVECTION_STATUS = "indicative"


def natural_convection_h(surface_c: float, ambient_c: float,
                         diameter_m: float,
                         air_props) -> tuple[float, float, float]:
    """
    (h, Ra, Nu) konveksi alami dari silinder horizontal, W/m2K.

    Korelasi Churchill-Chu (1975):

        Nu = { 0.60 + 0.387 Ra^(1/6) / [1 + (0.559/Pr)^(9/16)]^(8/27) }^2

    STATUS: 'indicative'. Papernya berbayar (Elsevier 1975) dan salinan
    open-access yang membandingkannya juga menolak diakses, sehingga
    koefisiennya TIDAK dapat saya verifikasi terhadap sumber primer.
    Yang dapat dan sudah diperiksa oleh tes modul ini adalah perilaku
    batasnya, yang memang harus dipenuhi korelasi mana pun:
      - Ra tinggi  -> Nu berskala Ra^(1/3), yaitu rezim turbulen di mana
        koefisien perpindahan panas tidak lagi bergantung diameter
      - Ra rendah  -> Nu -> 0.60^2 = 0.36, batas konduksi (konvergensinya
        lambat karena sukunya Ra^(1/6))
      - Nu naik monoton terhadap Ra
    Perlu ditegaskan: pemeriksaan itu menunjukkan bentuknya masuk akal,
    BUKAN memverifikasi koefisien 0.60/0.387/0.559 terhadap sumber primer.

    Kenapa ini penting: pengaruhnya pada RUGI PANAS kecil (~11% untuk
    rentang h yang wajar), tetapi pada SUHU PERMUKAAN besar - dan suhu
    permukaan itulah kriteria proteksi personel. Karena itu hasil modul
    selalu menyertakan pita sensitivitas, dan h boleh diisi manual.

    air_props: objek dengan atribut conductivity, kinematic_viscosity,
    dan prandtl pada suhu film.
    """
    if diameter_m <= 0:
        raise InsulationError("Diameter harus > 0.")
    dt = abs(surface_c - ambient_c)
    if dt < 1e-9:
        return 0.0, 0.0, 0.0

    t_film_k = (surface_c + ambient_c) / 2.0 + 273.15
    beta = 1.0 / t_film_k                 # gas ideal
    nu = air_props.kinematic_viscosity
    pr = air_props.prandtl
    k_air = air_props.conductivity
    if nu <= 0 or pr <= 0 or k_air <= 0:
        raise InsulationError("Properti udara tidak valid.")

    ra = G_ACC * beta * dt * diameter_m ** 3 / (nu * nu) * pr
    denom = (1.0 + (0.559 / pr) ** (9.0 / 16.0)) ** (8.0 / 27.0)
    nusselt = (0.60 + 0.387 * ra ** (1.0 / 6.0) / denom) ** 2
    return nusselt * k_air / diameter_m, ra, nusselt


def forced_convection_h(wind_m_s: float, diameter_m: float,
                        air_props) -> tuple[float, float, float]:
    """
    (h, Re, Nu) konveksi paksa lintang silinder - korelasi Churchill &
    Bernstein (1977), status 'indicative' dengan alasan yang sama.

        Nu = 0.3 + 0.62 Re^0.5 Pr^(1/3) / [1+(0.4/Pr)^(2/3)]^0.25
             * [1 + (Re/282000)^(5/8)]^(4/5)
    """
    if wind_m_s <= 0:
        return 0.0, 0.0, 0.0
    if diameter_m <= 0:
        raise InsulationError("Diameter harus > 0.")
    pr = air_props.prandtl
    re = wind_m_s * diameter_m / air_props.kinematic_viscosity
    nusselt = (0.3 + (0.62 * re ** 0.5 * pr ** (1.0 / 3.0)
                      / (1.0 + (0.4 / pr) ** (2.0 / 3.0)) ** 0.25)
               * (1.0 + (re / 282000.0) ** (5.0 / 8.0)) ** 0.8)
    return nusselt * air_props.conductivity / diameter_m, re, nusselt


@dataclass
class Layer:
    label: str
    r_in_m: float
    r_out_m: float
    conductivity: float
    resistance: float
    t_in_c: float
    t_out_c: float


@dataclass
class InsulationResult:
    heat_loss_w_per_m: float
    surface_temp_c: float
    ambient_c: float
    fluid_c: float
    layers: list[dict]
    total_resistance: float
    surface_resistance: float
    h_convection: float
    h_radiation: float
    h_total: float
    h_basis: str
    rayleigh: float | None
    reynolds: float | None
    nusselt: float | None
    iterations: int
    converged: bool
    touch_status: str
    touch_message: str
    cui_risk: bool
    cui_message: str
    sensitivity: list[dict]
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _air_props(temp_c: float):
    """Properti udara pada suhu film, dari CoolProp - bukan fit hardcoded."""
    from .fluid import air_properties
    return air_properties(temp_c)


def solve(od_pipe_m: float,
          insulation_thickness_m: float,
          fluid_temp_c: float,
          ambient_temp_c: float,
          insulation_k: float,
          emissivity: float = 0.9,
          wind_m_s: float = 0.0,
          h_surface_override: float | None = None,
          pipe_wall_m: float = 0.0,
          pipe_k: float = 45.0,
          touch_limit_c: float = DEFAULT_TOUCH_LIMIT_C,
          max_iter: int = 60,
          tol: float = 1e-6) -> InsulationResult:
    """
    Rugi panas dan suhu permukaan, diselesaikan iteratif.

    Suhu permukaan menentukan h (konveksi dan radiasi), dan h balik
    menentukan suhu permukaan - jadi tidak ada bentuk tertutup. Iterasi
    berhenti saat suhu permukaan tidak lagi bergerak.
    """
    if od_pipe_m <= 0:
        raise InsulationError("OD pipa harus > 0.")
    if insulation_thickness_m < 0:
        raise InsulationError("Tebal insulasi tidak boleh negatif.")
    if fluid_temp_c == ambient_temp_c:
        raise InsulationError(
            "Suhu fluida sama dengan ambien - tidak ada perpindahan panas.")

    r_pipe_out = od_pipe_m / 2.0
    r_pipe_in = r_pipe_out - pipe_wall_m
    r_ins = r_pipe_out + insulation_thickness_m
    d_out = 2.0 * r_ins

    warnings: list[str] = []
    layers: list[Layer] = []
    r_total_solid = 0.0

    if pipe_wall_m > 0 and r_pipe_in > 0:
        rp = cylindrical_resistance(r_pipe_in, r_pipe_out, pipe_k)
        r_total_solid += rp
        layers.append(Layer("Dinding pipa", r_pipe_in, r_pipe_out,
                            pipe_k, rp, fluid_temp_c, fluid_temp_c))

    if insulation_thickness_m > 0:
        ri = cylindrical_resistance(r_pipe_out, r_ins, insulation_k)
        r_total_solid += ri
        layers.append(Layer("Insulasi", r_pipe_out, r_ins,
                            insulation_k, ri, fluid_temp_c, fluid_temp_c))
    else:
        warnings.append(
            "Tebal insulasi nol: yang dihitung adalah pipa TELANJANG. "
            "Suhu permukaan akan mendekati suhu fluida.")

    # --- iterasi suhu permukaan
    ts = (fluid_temp_c + ambient_temp_c) / 2.0
    h_conv = h_rad = 0.0
    ra = re = nu = None
    it = 0
    converged = False
    for it in range(1, max_iter + 1):
        if h_surface_override is not None:
            if h_surface_override <= 0:
                raise InsulationError("h permukaan harus > 0.")
            h_tot = h_surface_override
            h_conv, h_rad = h_surface_override, 0.0
        else:
            props = _air_props((ts + ambient_temp_c) / 2.0)
            if wind_m_s > 0:
                h_conv, re, nu = forced_convection_h(wind_m_s, d_out, props)
                ra = None
            else:
                h_conv, ra, nu = natural_convection_h(
                    ts, ambient_temp_c, d_out, props)
                re = None
            h_rad = radiation_h(ts, ambient_temp_c, emissivity)
            h_tot = h_conv + h_rad
        if h_tot <= 0:
            raise InsulationError("Koefisien permukaan tidak valid.")

        r_surf = 1.0 / (2.0 * math.pi * r_ins * h_tot)
        q = (fluid_temp_c - ambient_temp_c) / (r_total_solid + r_surf)
        ts_new = ambient_temp_c + q * r_surf
        if abs(ts_new - ts) < tol:
            ts = ts_new
            converged = True
            break
        # relaksasi supaya tidak berosilasi
        ts = 0.5 * ts + 0.5 * ts_new

    if not converged:
        warnings.append(
            "Iterasi suhu permukaan tidak konvergen dalam {} langkah; hasil "
            "adalah nilai terakhir.".format(max_iter))

    r_surf = 1.0 / (2.0 * math.pi * r_ins * (h_conv + h_rad))
    r_total = r_total_solid + r_surf
    q = (fluid_temp_c - ambient_temp_c) / r_total

    # suhu antar-lapisan, dari sisi fluida ke luar
    t_cursor = fluid_temp_c
    layer_dicts = []
    for lay in layers:
        t_out = t_cursor - q * lay.resistance
        lay.t_in_c, lay.t_out_c = t_cursor, t_out
        t_cursor = t_out
        layer_dicts.append(asdict(lay))

    # --- proteksi personel
    if ts <= touch_limit_c:
        touch_status = "PASS"
        touch_msg = ("Suhu permukaan {:.1f} C di bawah batas sentuh {:.0f} C."
                     .format(ts, touch_limit_c))
    else:
        touch_status = "FAIL"
        touch_msg = ("Suhu permukaan {:.1f} C MELEBIHI batas sentuh {:.0f} C - "
                     "perlu insulasi lebih tebal atau pelindung sentuh."
                     .format(ts, touch_limit_c))

    # --- risiko CUI dinilai pada suhu logam pipa, bukan permukaan luar
    t_metal = layers[0].t_in_c if layers else fluid_temp_c
    cui = CUI_RANGE_C[0] <= t_metal <= CUI_RANGE_C[1]
    cui_msg = (
        "Suhu logam {:.0f} C berada di zona risiko corrosion under "
        "insulation ({:.0f} sampai {:.0f} C): air yang masuk tidak menguap "
        "dan terperangkap di bawah insulasi. Perlu coating pelindung dan "
        "vapour barrier yang utuh.".format(t_metal, *CUI_RANGE_C)
        if cui else
        "Suhu logam {:.0f} C di luar zona risiko CUI ({:.0f} sampai "
        "{:.0f} C).".format(t_metal, *CUI_RANGE_C))

    # --- pita sensitivitas terhadap h, karena korelasinya 'indicative'
    sens = []
    for h_try in (5.0, 8.0, 10.0, 15.0, 25.0):
        rs = 1.0 / (2.0 * math.pi * r_ins * h_try)
        q_try = (fluid_temp_c - ambient_temp_c) / (r_total_solid + rs)
        sens.append({"h": h_try, "heat_loss_w_per_m": q_try,
                     "surface_temp_c": ambient_temp_c + q_try * rs})

    if h_surface_override is None and h_rad > h_conv:
        warnings.append(
            "Radiasi ({:.2f} W/m2K) melebihi konveksi ({:.2f} W/m2K) di "
            "permukaan ini, sehingga EMISIVITAS cladding lebih menentukan "
            "daripada korelasi konveksi. Perhatikan: cladding aluminium "
            "mengilap (emisivitas rendah) justru membuat permukaan LEBIH "
            "PANAS karena kehilangan jalur pembuangan panas radiasi - "
            "berlawanan dengan dugaan umum, dan penting untuk batas "
            "sentuh.".format(h_rad, h_conv))

    if h_surface_override is None:
        warnings.append(
            "Koefisien konveksi permukaan memakai korelasi berstatus '{}' "
            "yang tidak dapat saya verifikasi ke sumber primer. "
            "Pengaruhnya pada rugi panas kecil, tetapi pada SUHU PERMUKAAN "
            "besar - lihat tabel sensitivitas, dan isi h manual bila punya "
            "nilai dari proyek Anda.".format(NATURAL_CONVECTION_STATUS))

    return InsulationResult(
        heat_loss_w_per_m=q, surface_temp_c=ts, ambient_c=ambient_temp_c,
        fluid_c=fluid_temp_c, layers=layer_dicts, total_resistance=r_total,
        surface_resistance=r_surf, h_convection=h_conv, h_radiation=h_rad,
        h_total=h_conv + h_rad,
        h_basis=("diisi user" if h_surface_override is not None
                 else ("konveksi paksa (angin {:.1f} m/s)".format(wind_m_s)
                       if wind_m_s > 0 else "konveksi alami")),
        rayleigh=ra, reynolds=re, nusselt=nu, iterations=it,
        converged=converged, touch_status=touch_status,
        touch_message=touch_msg, cui_risk=cui, cui_message=cui_msg,
        sensitivity=sens, warnings=warnings)


# Konduktivitas termal bahan insulasi yang lazim, W/m.K. STATUS: indicative
# - nilai representatif yang dipublikasi luas, bukan data produk tertentu.
# k bahan insulasi NAIK terhadap suhu, dan angka di sini adalah nilai
# rata-rata untuk rentang pakainya. Untuk desain, ambil kurva k(T) dari
# datasheet pabrikan dan isi k secara manual.
INSULATION_MATERIALS: dict[str, dict] = {
    "mineral_wool": {"label": "Mineral wool / rockwool", "k": 0.045,
                     "max_c": 650.0},
    "glass_wool": {"label": "Glass wool", "k": 0.040, "max_c": 450.0},
    "calcium_silicate": {"label": "Calcium silicate", "k": 0.065,
                         "max_c": 650.0},
    "cellular_glass": {"label": "Cellular glass (foamglas)", "k": 0.045,
                       "max_c": 430.0},
    "pir": {"label": "PIR / polyisocyanurate", "k": 0.026, "max_c": 140.0},
    "aerogel": {"label": "Aerogel blanket", "k": 0.020, "max_c": 650.0},
    "ceramic_fibre": {"label": "Ceramic fibre", "k": 0.10, "max_c": 1100.0},
}
MATERIAL_STATUS = "indicative"

# Emisivitas permukaan cladding. STATUS: indicative.
CLADDING_EMISSIVITY: dict[str, dict] = {
    "galvanised": {"label": "Baja galvanis", "emissivity": 0.9},
    "painted": {"label": "Dicat", "emissivity": 0.9},
    "stainless_dull": {"label": "Stainless, buram", "emissivity": 0.4},
    "aluminium_oxidised": {"label": "Aluminium teroksidasi", "emissivity": 0.2},
    "aluminium_bright": {"label": "Aluminium mengilap", "emissivity": 0.1},
}


def material_list() -> list[dict]:
    return [{"key": k, "label": v["label"], "k": v["k"],
             "max_c": v["max_c"], "status": MATERIAL_STATUS}
            for k, v in INSULATION_MATERIALS.items()]


def cladding_list() -> list[dict]:
    return [{"key": k, "label": v["label"], "emissivity": v["emissivity"]}
            for k, v in CLADDING_EMISSIVITY.items()]


def material_k(key: str) -> tuple[float, float, str]:
    """(k, suhu maks, label) untuk satu bahan insulasi."""
    m = INSULATION_MATERIALS.get(key)
    if m is None:
        raise InsulationError(
            "Bahan insulasi {!r} tidak dikenal. Pilihan: {}.".format(
                key, ", ".join(INSULATION_MATERIALS)))
    return m["k"], m["max_c"], m["label"]
