"""
Rating tekanan-suhu flange ASME B16.5 - murni SI, tanpa schema.

Yang dikerjakan modul ini adalah LOGIKANYA, bukan angkanya:

    - cari rating pada suhu desain lewat interpolasi linear antar titik tabel
    - pilih kelas flange paling rendah yang ratingnya >= tekanan desain
    - laporkan margin, dan tolak bila di luar rentang suhu tabel

Semua itu dapat diperiksa kebenarannya tanpa mengakses standar. Yang TIDAK
dapat diverifikasi adalah tabel angkanya sendiri (B16.5 berbayar), sehingga
tabelnya ditaruh di data/flange_ratings.json yang bisa diedit dan ditandai
'verified' oleh pemakai - pola yang sama dengan data/allowable_stress.json
dan data/sanitary_tubes.json.

Interpolasi linear antar titik suhu adalah praktik yang diizinkan B16.5.
EKSTRAPOLASI di luar rentang tabel tidak dilakukan: di ujung atas rentang,
rating turun cepat karena masuk daerah creep, dan menarik garis lurus ke
luar tabel akan memberi angka yang terlalu besar - tidak konservatif.
"""
from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "flange_ratings.json"

_cache: dict | None = None
_cache_mtime: float | None = None
_lock = threading.Lock()


class FlangeError(ValueError):
    pass


def _load() -> dict:
    global _cache, _cache_mtime
    with _lock:
        if not DATA_FILE.is_file():
            raise FlangeError(
                "File rating flange tidak ditemukan di {}.".format(DATA_FILE))
        mtime = DATA_FILE.stat().st_mtime
        if _cache is None or _cache_mtime != mtime:
            try:
                _cache = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise FlangeError(
                    "File {} bukan JSON yang valid: {}".format(
                        DATA_FILE.name, exc)) from exc
            _cache_mtime = mtime
        return _cache


def _group(name: str | None = None) -> tuple[str, dict]:
    data = _load()
    groups = data.get("groups") or {}
    if not groups:
        raise FlangeError(
            "File {} tidak memuat satu pun grup material.".format(
                DATA_FILE.name))
    key = name or data.get("default_group") or next(iter(groups))
    spec = groups.get(key)
    if spec is None:
        raise FlangeError(
            "Grup material flange {!r} tidak ada. Yang tersedia: {}.".format(
                key, ", ".join(sorted(groups))))
    return key, spec


def validate_group(spec: dict) -> list[str]:
    """
    Periksa konsistensi tabel yang diedit pemakai.

    Bukan memverifikasi angkanya benar terhadap B16.5 - itu mustahil dari
    sini - melainkan menangkap salah ketik yang menghasilkan tabel mustahil.
    """
    problems: list[str] = []
    temps = spec.get("temperatures_c") or []
    if len(temps) < 2:
        problems.append("temperatures_c butuh minimal dua titik suhu.")
    if any(b <= a for a, b in zip(temps, temps[1:])):
        problems.append("temperatures_c harus urut menaik tanpa duplikat.")

    for cls, ratings in (spec.get("classes") or {}).items():
        if len(ratings) != len(temps):
            problems.append(
                "Kelas {}: jumlah rating ({}) tidak sama dengan jumlah suhu "
                "({}).".format(cls, len(ratings), len(temps)))
            continue
        if any(r <= 0 for r in ratings):
            problems.append("Kelas {}: ada rating <= 0.".format(cls))
        # Rating harus turun (atau tetap) seiring naiknya suhu - kekuatan
        # material tidak bertambah saat dipanaskan.
        naik = [temps[i + 1] for i in range(len(ratings) - 1)
                if ratings[i + 1] > ratings[i] + 1e-9]
        if naik:
            problems.append(
                "Kelas {}: rating NAIK saat suhu naik pada {} C - mustahil "
                "secara fisis, periksa salah ketik.".format(cls, naik))

    # Kelas yang lebih tinggi harus punya rating lebih besar pada suhu sama.
    classes = spec.get("classes") or {}
    try:
        ordered = sorted(classes, key=lambda c: float(c))
    except (TypeError, ValueError):
        ordered = []
        problems.append("Nama kelas harus berupa angka (150, 300, ...).")
    for lo, hi in zip(ordered, ordered[1:]):
        a, b = classes[lo], classes[hi]
        if len(a) == len(b):
            bad = [temps[i] for i in range(len(a)) if b[i] <= a[i]]
            if bad:
                problems.append(
                    "Kelas {} tidak lebih kuat dari kelas {} pada suhu {} C - "
                    "periksa salah ketik.".format(hi, lo, bad))
    return problems


def rating_at(group: str | None, cls: str, temperature_c: float) -> float:
    """Rating (barg) satu kelas pada suhu tertentu, interpolasi linear."""
    key, spec = _group(group)
    classes = spec.get("classes") or {}
    ratings = classes.get(str(cls))
    if ratings is None:
        raise FlangeError(
            "Kelas flange {!r} tidak ada di grup {!r}. Yang tersedia: "
            "{}.".format(cls, key, ", ".join(sorted(classes))))
    temps = spec.get("temperatures_c") or []
    if len(temps) != len(ratings):
        raise FlangeError(
            "Tabel grup {!r} rusak: jumlah suhu dan rating berbeda.".format(key))

    if temperature_c < temps[0] - 1e-9 or temperature_c > temps[-1] + 1e-9:
        raise FlangeError(
            "Suhu desain {:.1f} C di luar rentang tabel grup {} ({:.0f} "
            "sampai {:.0f} C). Ekstrapolasi tidak dilakukan karena di ujung "
            "atas rating turun cepat (daerah creep) - menarik garis lurus ke "
            "luar tabel akan memberi rating yang terlalu besar.".format(
                temperature_c, key, temps[0], temps[-1]))

    for i in range(len(temps) - 1):
        t0, t1 = temps[i], temps[i + 1]
        if t0 - 1e-9 <= temperature_c <= t1 + 1e-9:
            if t1 == t0:
                return ratings[i]
            f = (temperature_c - t0) / (t1 - t0)
            return ratings[i] + f * (ratings[i + 1] - ratings[i])
    return ratings[-1]


@dataclass
class FlangeSelection:
    group: str
    group_label: str
    status: str
    temperature_c: float
    design_pressure_barg: float
    selected_class: str | None
    selected_rating_barg: float | None
    margin_pct: float | None
    candidates: list[dict]
    status_verdict: str          # "PASS" | "FAIL"
    message: str
    warnings: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def select_class(design_pressure_barg: float,
                 temperature_c: float,
                 group: str | None = None) -> FlangeSelection:
    """Kelas flange paling rendah yang ratingnya memenuhi tekanan desain."""
    if design_pressure_barg <= 0:
        raise FlangeError("Tekanan desain harus > 0.")
    key, spec = _group(group)
    warnings: list[str] = []

    problems = validate_group(spec)
    if problems:
        raise FlangeError(
            "Tabel grup {!r} di {} tidak konsisten: {}".format(
                key, DATA_FILE.name, " ".join(problems)))

    status = spec.get("status", "indicative")
    if status != "verified":
        warnings.append(
            "Rating grup {} berstatus '{}': belum diverifikasi terhadap teks "
            "ASME B16.5 (standarnya berbayar). Cocokkan ke salinan edisi "
            "proyek Anda di {}, lalu tandai 'verified'.".format(
                key, status, DATA_FILE.name))

    cands = []
    for cls in sorted((spec.get("classes") or {}), key=lambda c: float(c)):
        r = rating_at(key, cls, temperature_c)
        cands.append({
            "class": cls,
            "rating_barg": r,
            "adequate": r >= design_pressure_barg,
            "margin_pct": (r / design_pressure_barg - 1.0) * 100.0,
        })

    chosen = next((c for c in cands if c["adequate"]), None)
    if chosen is None:
        best = cands[-1] if cands else None
        return FlangeSelection(
            group=key, group_label=spec.get("label", key), status=status,
            temperature_c=temperature_c,
            design_pressure_barg=design_pressure_barg,
            selected_class=None, selected_rating_barg=None, margin_pct=None,
            candidates=cands, status_verdict="FAIL",
            message=("Tidak ada kelas flange di grup {} yang memenuhi {:.3g} "
                     "barg pada {:.0f} C. Kelas tertinggi ({}) hanya "
                     "{:.3g} barg.".format(
                         key, design_pressure_barg, temperature_c,
                         best["class"] if best else "-",
                         best["rating_barg"] if best else 0.0)),
            warnings=warnings)

    return FlangeSelection(
        group=key, group_label=spec.get("label", key), status=status,
        temperature_c=temperature_c,
        design_pressure_barg=design_pressure_barg,
        selected_class=chosen["class"],
        selected_rating_barg=chosen["rating_barg"],
        margin_pct=chosen["margin_pct"],
        candidates=cands, status_verdict="PASS",
        message=("Class {} cukup: rating {:.3g} barg pada {:.0f} C terhadap "
                 "tekanan desain {:.3g} barg (margin {:.1f}%).".format(
                     chosen["class"], chosen["rating_barg"], temperature_c,
                     design_pressure_barg, chosen["margin_pct"])),
        warnings=warnings)


def group_list() -> list[dict]:
    data = _load()
    out = []
    for key, spec in (data.get("groups") or {}).items():
        temps = spec.get("temperatures_c") or []
        out.append({
            "key": key, "label": spec.get("label", key),
            "standard": spec.get("standard", ""),
            "status": spec.get("status", "indicative"),
            "classes": sorted((spec.get("classes") or {}),
                              key=lambda c: float(c)),
            "temp_min_c": temps[0] if temps else None,
            "temp_max_c": temps[-1] if temps else None,
        })
    return out


def default_group() -> str:
    return _group()[0]
