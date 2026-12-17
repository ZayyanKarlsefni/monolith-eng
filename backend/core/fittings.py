"""
Kerugian minor (fitting & valve) - metode Crane TP-410.

Crane menyatakan resistansi fitting sebagai:

    K = (L/D) * f_T

dengan f_T = friction factor pada aliran turbulen penuh untuk pipa
commercial steel pada ukuran nominal tersebut (Crane TP-410 tabel A-26).
Nilai (L/D) bersifat tetap per jenis fitting.

Beberapa item (entrance, exit, reducer) tidak mengikuti pola f_T dan
memakai K tetap atau rumus geometrik - ditandai type "fixed"/"beta".

Total head loss:
    dP_minor = (sum K) * rho * v^2 / 2
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .pipe_data import NPS_ORDER

# ------------------------------------------- f_T Crane TP-410 tabel A-26
# NPS -> friction factor turbulen penuh (commercial steel)
_FT_TABLE: list[tuple[str, float]] = [
    ("1/2", 0.027), ("3/4", 0.025), ("1", 0.023), ("1-1/4", 0.022),
    ("1-1/2", 0.021), ("2", 0.019), ("2-1/2", 0.018), ("3", 0.018),
    ("4", 0.017), ("5", 0.016), ("6", 0.015), ("8", 0.014),
    ("10", 0.014), ("12", 0.013), ("14", 0.013), ("16", 0.013),
    ("18", 0.012), ("20", 0.012), ("24", 0.012),
]
_FT_MAP = dict(_FT_TABLE)


def friction_factor_turbulent(nps: str) -> float:
    """f_T Crane untuk NPS tertentu; di luar tabel diambil nilai terdekat."""
    nps = str(nps).strip()
    if nps in _FT_MAP:
        return _FT_MAP[nps]
    try:
        idx = NPS_ORDER.index(nps)
    except ValueError:
        return 0.015
    # cari NPS terdekat yang ada di tabel
    best, best_dist = 0.015, 10 ** 9
    for name, ft in _FT_TABLE:
        d = abs(NPS_ORDER.index(name) - idx)
        if d < best_dist:
            best, best_dist = ft, d
    return best


# ------------------------------------------------------- katalog fitting
# key: ("ft", L/D) -> K = (L/D)*f_T
#      ("fixed", K) -> K tetap
@dataclass(frozen=True)
class FittingDef:
    label: str
    kind: str          # "ft" | "fixed" | "special"
    value: float       # L/D untuk "ft", K untuk "fixed"
    group: str
    note: str = ""


FITTINGS: dict[str, FittingDef] = {
    # ---- elbow & bend
    "elbow_90_std":      FittingDef("Elbow 90 deg, standard (r/D=1)", "ft", 30, "Elbow & bend"),
    "elbow_90_lr":       FittingDef("Elbow 90 deg, long radius (r/D=1.5)", "ft", 16, "Elbow & bend"),
    "elbow_90_3d":       FittingDef("Bend 90 deg, r/D=3", "ft", 12, "Elbow & bend"),
    "elbow_90_5d":       FittingDef("Bend 90 deg, r/D=5", "ft", 17, "Elbow & bend"),
    "elbow_45_std":      FittingDef("Elbow 45 deg, standard", "ft", 16, "Elbow & bend"),
    "elbow_45_lr":       FittingDef("Elbow 45 deg, long radius", "ft", 8, "Elbow & bend"),
    "miter_90":          FittingDef("Miter bend 90 deg (tanpa vane)", "ft", 60, "Elbow & bend"),
    "return_180":        FittingDef("Return bend 180 deg", "ft", 50, "Elbow & bend"),

    # ---- tee
    "tee_run":           FittingDef("Tee, aliran lurus (through run)", "ft", 20, "Tee"),
    "tee_branch":        FittingDef("Tee, aliran ke cabang (branch)", "ft", 60, "Tee"),

    # ---- valve
    "gate_valve":        FittingDef("Gate valve, full open", "ft", 8, "Valve"),
    "gate_valve_75":     FittingDef("Gate valve, 3/4 open", "ft", 35, "Valve"),
    "gate_valve_50":     FittingDef("Gate valve, 1/2 open", "ft", 160, "Valve"),
    "globe_valve":       FittingDef("Globe valve, full open", "ft", 340, "Valve"),
    "angle_valve":       FittingDef("Angle valve, full open", "ft", 150, "Valve"),
    "ball_valve_full":   FittingDef("Ball valve, full bore", "ft", 3, "Valve"),
    "ball_valve_red":    FittingDef("Ball valve, reduced bore", "ft", 25, "Valve"),
    "plug_valve":        FittingDef("Plug valve, straightway", "ft", 18, "Valve"),
    "plug_valve_3way":   FittingDef("Plug valve, 3-way through flow", "ft", 30, "Valve"),
    "butterfly_2_8":     FittingDef('Butterfly valve, 2"-8"', "ft", 45, "Valve"),
    "butterfly_10_14":   FittingDef('Butterfly valve, 10"-14"', "ft", 35, "Valve"),
    "butterfly_16_24":   FittingDef('Butterfly valve, 16"-24"', "ft", 25, "Valve"),
    "diaphragm_valve":   FittingDef("Diaphragm valve, full open", "ft", 149, "Valve"),
    "check_swing":       FittingDef("Check valve, swing type", "ft", 50, "Valve"),
    "check_lift":        FittingDef("Check valve, lift type", "ft", 600, "Valve"),
    "check_tilting":     FittingDef("Check valve, tilting disc", "ft", 40, "Valve"),
    "foot_valve":        FittingDef("Foot valve dengan strainer (poppet disc)", "ft", 420, "Valve"),
    "strainer_y":        FittingDef("Strainer Y-type (bersih)", "ft", 250, "Valve",
                                    "Sangat bergantung desain - konfirmasi ke vendor"),
    "strainer_basket":   FittingDef("Strainer basket/T-type (bersih)", "fixed", 1.5, "Valve",
                                    "Nilai clean; fouled bisa 3-5x lebih besar"),

    # ---- entrance & exit (K tetap, bukan f_T)
    "entrance_sharp":    FittingDef("Pipe entrance, sharp-edged (flush)", "fixed", 0.50, "Entrance / exit"),
    "entrance_inward":   FittingDef("Pipe entrance, inward projecting", "fixed", 0.78, "Entrance / exit"),
    "entrance_rounded":  FittingDef("Pipe entrance, slightly rounded", "fixed", 0.23, "Entrance / exit"),
    "entrance_bell":     FittingDef("Pipe entrance, bell-mouth", "fixed", 0.04, "Entrance / exit"),
    "exit_pipe":         FittingDef("Pipe exit ke vessel/atmosfer", "fixed", 1.00, "Entrance / exit"),

    # ---- peralatan inline
    "orifice_meter":     FittingDef("Orifice plate meter (perkiraan kasar)", "fixed", 2.5, "Inline item",
                                    "Pakai perhitungan orifice sebenarnya bila kritikal"),
    "flow_nozzle":       FittingDef("Flow nozzle", "fixed", 1.0, "Inline item"),
    "venturi":           FittingDef("Venturi meter (permanent loss)", "fixed", 0.25, "Inline item"),
    "flange_pair":       FittingDef("Sepasang flange (weld neck, matched bore)", "fixed", 0.05, "Inline item"),
}


# --------------------------------------------------- reducer / expander
def k_sudden_contraction(beta: float) -> float:
    """
    Kontraksi mendadak, Crane TP-410 rumus 1.
    beta = d_kecil / d_besar. K mengacu ke kecepatan di pipa KECIL.
    """
    beta = _check_beta(beta)
    return 0.5 * (1.0 - beta ** 2)


def k_sudden_enlargement(beta: float) -> float:
    """
    Ekspansi mendadak (Borda-Carnot), K mengacu ke kecepatan di pipa KECIL.
    """
    beta = _check_beta(beta)
    return (1.0 - beta ** 2) ** 2


def k_gradual_contraction(beta: float, angle_deg: float) -> float:
    """
    Reducer bertahap, Crane TP-410 rumus 2 & 3.
    angle_deg = sudut total kerucut (included angle).
    """
    beta = _check_beta(beta)
    th = math.radians(angle_deg)
    if angle_deg <= 45.0:
        return 0.8 * math.sin(th / 2.0) * (1.0 - beta ** 2) / beta ** 4
    return 0.5 * math.sqrt(math.sin(th / 2.0)) * (1.0 - beta ** 2) / beta ** 4


def k_gradual_enlargement(beta: float, angle_deg: float) -> float:
    """Expander bertahap, Crane TP-410 rumus 4 & 5."""
    beta = _check_beta(beta)
    th = math.radians(angle_deg)
    if angle_deg <= 45.0:
        return 2.6 * math.sin(th / 2.0) * (1.0 - beta ** 2) ** 2 / beta ** 4
    return (1.0 - beta ** 2) ** 2 / beta ** 4


def _check_beta(beta: float) -> float:
    if not (0.0 < beta < 1.0):
        raise ValueError(
            "beta (d_kecil/d_besar) harus antara 0 dan 1, dapat {}".format(beta)
        )
    return beta


# --------------------------------------------------------------- agregasi
@dataclass
class FittingItem:
    key: str
    quantity: int = 1
    k_override: float | None = None       # untuk K custom dari vendor
    beta: float | None = None             # untuk reducer/expander
    angle_deg: float | None = None


@dataclass
class FittingResult:
    key: str
    label: str
    quantity: int
    k_each: float
    k_total: float
    equivalent_length_m: float
    basis: str


def resolve_k(item: FittingItem, nps: str, f_darcy: float, id_m: float) -> FittingResult:
    """
    Hitung K satu jenis fitting.

    f_darcy dipakai hanya untuk mengubah K menjadi equivalent length
    (L_eq = K*D/f), bukan untuk menghitung K itu sendiri - K memakai f_T
    sesuai Crane.
    """
    ft = friction_factor_turbulent(nps)

    if item.k_override is not None:
        k_each, label, basis = item.k_override, "Custom K", "user-defined"
    elif item.key in ("reducer_sudden", "expander_sudden",
                      "reducer_gradual", "expander_gradual"):
        beta = item.beta if item.beta is not None else 0.75
        ang = item.angle_deg if item.angle_deg is not None else 30.0
        if item.key == "reducer_sudden":
            k_each, label = k_sudden_contraction(beta), "Sudden contraction"
        elif item.key == "expander_sudden":
            k_each, label = k_sudden_enlargement(beta), "Sudden enlargement"
        elif item.key == "reducer_gradual":
            k_each, label = k_gradual_contraction(beta, ang), "Gradual reducer"
        else:
            k_each, label = k_gradual_enlargement(beta, ang), "Gradual expander"
        label = "{} (beta={:.2f})".format(label, beta)
        basis = "Crane TP-410 geometric"
    else:
        d = FITTINGS.get(item.key)
        if d is None:
            raise ValueError(
                "Fitting tidak dikenal: {!r}. Lihat /api/fittings.".format(item.key)
            )
        label = d.label
        if d.kind == "ft":
            k_each = d.value * ft
            basis = "K = {:.0f} x f_T ({:.3f})".format(d.value, ft)
        else:
            k_each = d.value
            basis = "K tetap = {:.3f}".format(d.value)

    qty = max(int(item.quantity), 0)
    k_total = k_each * qty
    l_eq = k_total * id_m / f_darcy if f_darcy > 0 else 0.0
    return FittingResult(
        key=item.key, label=label, quantity=qty,
        k_each=k_each, k_total=k_total,
        equivalent_length_m=l_eq, basis=basis,
    )


def catalog() -> list[dict]:
    """Katalog untuk dropdown frontend."""
    out = [
        {"key": k, "label": d.label, "group": d.group,
         "kind": d.kind, "value": d.value, "note": d.note}
        for k, d in FITTINGS.items()
    ]
    out += [
        {"key": "reducer_sudden", "label": "Sudden contraction (reducer)",
         "group": "Reducer / expander", "kind": "beta", "value": 0, "note": "Butuh beta"},
        {"key": "expander_sudden", "label": "Sudden enlargement (expander)",
         "group": "Reducer / expander", "kind": "beta", "value": 0, "note": "Butuh beta"},
        {"key": "reducer_gradual", "label": "Gradual reducer (conical)",
         "group": "Reducer / expander", "kind": "beta", "value": 0,
         "note": "Butuh beta + included angle"},
        {"key": "expander_gradual", "label": "Gradual expander (conical)",
         "group": "Reducer / expander", "kind": "beta", "value": 0,
         "note": "Butuh beta + included angle"},
    ]
    return out
