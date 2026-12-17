"""
Uji regresi modul batch (line list), termasuk integrasi ASME B31.3.

Jalankan:  python -m tests.test_batch
"""
from __future__ import annotations

import csv
import io
import sys

from backend.core import batch as B
from backend.models.schemas import (
    CriteriaInput, FittingInput, LineInput, MaterialInput,
    PressureDesignInput, Quantity, SizingRequest,
)

PASSED = FAILED = 0


def check(name: str, got, want, tol=1e-6):
    global PASSED, FAILED
    if isinstance(want, (int, float)) and isinstance(got, (int, float)) \
            and not isinstance(want, bool) and not isinstance(got, bool):
        ok = abs(got - want) <= tol * max(1.0, abs(want))
    else:
        ok = got == want
    if ok:
        PASSED += 1
        print("  PASS  {}".format(name))
    else:
        FAILED += 1
        print("  FAIL  {}  ->  got {!r}, want {!r}".format(name, got, want))


def section(title: str):
    print("\n== {} ==".format(title))


HEAD = ("tag,phase,service,fluid,pressure,pressure_unit,temperature,"
        "temperature_unit,flow_basis,flow,flow_unit,length,length_unit,"
        "schedule,nps_max,material,design_pressure,design_pressure_unit,"
        "design_temperature,design_temperature_unit,corrosion_allowance,"
        "corrosion_allowance_unit,min_schedule,allowable_stress,"
        "allowable_stress_unit,fit_elbow_90_lr")


def sheet(*rows: str) -> list[dict]:
    return B.parse_csv(HEAD + "\n" + "\n".join(rows) + "\n")


BASE = ("{tag},liquid,pump_discharge,Water / Steam,8,barg,40,C,volumetric,"
        "120,m3/h,250,m,40,16,{pd}")

# ------------------------------------------------------------- template
section("Template CSV")
text = B.template_csv()
rows = list(csv.reader(io.StringIO(text)))
check("lebar header = kolom + kolom fitting",
      len(rows[0]), len(B.COLUMNS) + len(B.FIT_COLUMNS))
check("semua baris selebar header",
      all(len(r) == len(rows[0]) for r in rows), True)
check("baris keterangan dilewati saat di-parse ulang",
      len(B.parse_csv(text)), len(B._EXAMPLES))
check("kolom B31.3 ada di template", "design_pressure" in rows[0], True)
check("kolom hasil B31.3 terdaftar",
      "pd_verdict" in B.RESULT_COLUMNS and "pd_mawp" in B.RESULT_COLUMNS, True)

# -------------------------------------------------- aktivasi per baris
section("Aktivasi pemeriksaan B31.3")
r_none = sheet(BASE.format(tag="L-01", pd=",,,,,,,,,,10"))
res = B.run_batch(r_none, SizingRequest())
check("baris tanpa kolom B31.3 -> tidak diperiksa", res[0]["pd_verdict"], "")
check("sizing hidraulik tetap jalan", res[0]["verdict"], "PASS")

r_row = sheet(BASE.format(
    tag="L-02", pd="A106-B,16,barg,80,C,3,mm,40,,,10"))
res = B.run_batch(r_row, SizingRequest())
check("baris yang mengisi kolom B31.3 -> diperiksa",
      res[0]["pd_verdict"], "PASS")
check("material diteruskan", res[0]["pd_material"], "ASTM A106 Gr B")
check("status data material dilaporkan",
      res[0]["pd_material_status"], "indicative")
check("wall terisi", res[0]["pd_wall_mm"], 7.11, 1e-9)

# defaults mengaktifkan untuk baris yang mengosongkan
defaults = SizingRequest(pressure_design=PressureDesignInput(
    enabled=True,
    design_pressure=Quantity(value=16, unit="barg"),
    design_temperature=Quantity(value=80, unit="C"),
    material=MaterialInput(material_id="A106-B"),
    corrosion_allowance=Quantity(value=3, unit="mm"),
    min_schedule="40"))
res = B.run_batch(r_none, defaults)
check("defaults mengaktifkan B31.3 untuk baris kosong",
      res[0]["pd_verdict"], "PASS")

# nilai baris menang atas defaults
r_over = sheet(BASE.format(tag="L-03", pd=",200,barg,200,C,3,mm,40,,,10"))
res = B.run_batch(r_over, defaults)
check("tekanan desain baris menang atas defaults",
      res[0]["pd_verdict"], "FAIL")
check("schedule pengganti disarankan",
      res[0]["pd_suggested_schedule"], "160")

# S manual mengalahkan database
r_man = sheet(BASE.format(tag="L-04", pd=",16,barg,80,C,3,mm,40,20,ksi,10"))
res = B.run_batch(r_man, SizingRequest())
check("S manual dipakai", res[0]["pd_material_status"], "manual")
check("S manual 20 ksi memberi hasil PASS", res[0]["pd_verdict"], "PASS")

# ------------------------------------------------------------ campuran
section("Line list campuran")
mixed = sheet(
    BASE.format(tag="M-01", pd="A106-B,16,barg,80,C,3,mm,40,,,10"),
    BASE.format(tag="M-02", pd=",,,,,,,,,,10"),
    BASE.format(tag="M-03", pd="A106-B,200,barg,200,C,3,mm,40,,,10"),
)
res = B.run_batch(mixed, SizingRequest())
check("tiga baris terproses", len(res), 3)
check("baris 1 diperiksa", res[0]["pd_verdict"], "PASS")
check("baris 2 dilewati", res[1]["pd_verdict"], "")
check("baris 3 gagal", res[2]["pd_verdict"], "FAIL")
check("baris yang dilewati tidak mengganggu hidraulik baris lain",
      [r["verdict"] for r in res], ["PASS", "PASS", "PASS"])

# ----------------------------------------------------------- ketahanan
section("Ketahanan terhadap input buruk")
bad = sheet(
    BASE.format(tag="B-01", pd="TIDAK-ADA,16,barg,80,C,3,mm,40,,,10"),
    BASE.format(tag="B-02", pd="A106-B,16,barg,900,C,3,mm,40,,,10"),
)
res = B.run_batch(bad, SizingRequest())
check("material tidak dikenal -> pd_verdict ERROR", res[0]["pd_verdict"], "ERROR")
check("baris material salah tetap punya hasil hidraulik",
      res[0]["verdict"], "PASS")
check("suhu di luar tabel -> pd_verdict ERROR", res[1]["pd_verdict"], "ERROR")
check("pesan error ikut dilaporkan",
      len(res[0]["pd_material"]) > 0, True)

# baris tanpa flow -> ERROR, tapi baris lain tetap jalan
no_flow = B.parse_csv(
    HEAD + "\n"
    + "N-01,liquid,pump_discharge,Water / Steam,8,barg,40,C,volumetric,,"
      "m3/h,250,m,40,16,,,,,,,,,,,10\n"
    + BASE.format(tag="N-02", pd=",,,,,,,,,,10") + "\n")
res = B.run_batch(no_flow, SizingRequest())
check("baris tanpa flow -> status ERROR", res[0]["status"], "ERROR")
check("baris berikutnya tetap diproses", res[1]["verdict"], "PASS")

# --------------------------------------------------------------- ekspor
section("Ekspor")
res = B.run_batch(mixed, SizingRequest())
csv_out = B.results_to_csv(res)
hdr = next(csv.reader(io.StringIO(csv_out)))
check("header CSV = RESULT_COLUMNS", hdr, B.RESULT_COLUMNS)
check("baris CSV sesuai jumlah hasil",
      len(list(csv.reader(io.StringIO(csv_out)))) - 1, len(res))
xlsx = B.results_to_xlsx(res)
check("XLSX terbentuk", len(xlsx) > 3000, True)
check("XLSX diawali signature ZIP", xlsx[:2], b"PK")

# ------------------------------------------------- override eksplisit nol
section("Override eksplisit nol (bug falsy-zero)")
# Sebelum diperbaiki: `if n and n > 0` memperlakukan kolom bernilai "0"
# sama seperti kolom kosong, sehingga baris yang SENGAJA menyatakan
# "0 fitting" atau "C=0" diam-diam mewarisi default global alih-alih
# benar-benar dikosongkan/dinolkan.
HEAD_ZERO = ("tag,phase,service,fluid,pressure,pressure_unit,temperature,"
            "temperature_unit,flow_basis,flow,flow_unit,length,length_unit,"
            "schedule,nps_max,erosional_c,fit_gate_valve")
row_zero = B.parse_csv(
    HEAD_ZERO + "\n"
    + "L-01,liquid,pump_discharge,Water / Steam,8,barg,40,C,volumetric,"
      "120,m3/h,250,m,40,16,0,0\n")[0]

defaults_with_fitting = SizingRequest(
    line=LineInput(fittings=[FittingInput(key="gate_valve", quantity=4)]),
    criteria=CriteriaInput(erosional_c=100.0))
req_zero = B.row_to_request(row_zero, defaults_with_fitting)
check("fit_gate_valve=0 eksplisit -> fitting dihapus, bukan warisi default 4",
      req_zero.line.fittings, [])
check("erosional_c=0 eksplisit -> terpakai, bukan warisi default 100",
      req_zero.criteria.erosional_c, 0.0)

row_blank = B.parse_csv(
    HEAD_ZERO + "\n"
    + "L-02,liquid,pump_discharge,Water / Steam,8,barg,40,C,volumetric,"
      "120,m3/h,250,m,40,16,,\n")[0]
req_blank = B.row_to_request(row_blank, defaults_with_fitting)
check("kolom benar-benar kosong -> tetap warisi default fitting",
      [f.key for f in req_blank.line.fittings], ["gate_valve"])
check("kolom benar-benar kosong -> tetap warisi default erosional_c",
      req_blank.criteria.erosional_c, 100.0)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
