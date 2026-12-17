import type { SizingResponse } from '../../types/api';
import { NoticeBox } from '../ui/NoticeBox';
import { VerdictBadge } from '../ui/VerdictBadge';

interface SizingResultsProps {
  data: SizingResponse | null;
  loading: boolean;
  error: string | null;
}

function fmt(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

export function SizingResults({ data, loading, error }: SizingResultsProps) {
  if (loading) {
    return (
      <section className="lc-panel" aria-live="polite" aria-busy="true">
        <h2 className="panel-title">Hasil Perhitungan</h2>
        <div className="empty-state">
          <h3>Menghitung ukuran pipa...</h3>
          <p>Memproses properti fluida CoolProp dan kriteria hidraulik di backend FastAPI.</p>
        </div>
      </section>
    );
  }

  if (error) {
    return (
      <section className="lc-panel" aria-live="assertive">
        <h2 className="panel-title">Hasil Perhitungan</h2>
        <NoticeBox variant="err" title="Perhitungan gagal">
          {error}
        </NoticeBox>
      </section>
    );
  }

  if (!data) {
    return (
      <section className="lc-panel">
        <h2 className="panel-title">Hasil Perhitungan</h2>
        <div className="empty-state">
          <h3>Belum ada hasil sizing</h3>
          <p>
            Lengkapi kondisi operasi, laju aliran, dan panjang line di panel kiri, lalu tekan{' '}
            <strong>Hitung Ukuran Pipa</strong>.
          </p>
        </div>
      </section>
    );
  }

  const s = data.selected;
  const p = s.pipe;
  const h = s.hydraulics;
  const disp = s.display;
  const u = disp.units;

  const dpRows = [
    ['Gesekan pipa lurus', disp.dp_friction],
    ['Fitting & valve (minor loss)', disp.dp_fittings],
    ['Elevasi (statik)', disp.dp_static],
    ['Peralatan inline', disp.dp_equipment],
  ] as const;
  const dpTotalNonZero = Math.abs(disp.dp_total) > 1e-12 ? disp.dp_total : null;
  const allWarnings = [...(data.warnings ?? []), ...(h.warnings ?? [])];

  return (
    <section className="lc-panel" aria-live="polite">
      <h2 className="panel-title">Hasil Perhitungan</h2>

      <div className="result-headline">
        <div>
          <div className="headline-size">{p.label}</div>
          <div className="headline-meta">
            {p.standard} | OD {fmt(p.od_mm, 1)} mm | t {fmt(p.wall_mm, 2)} mm | ID {fmt(p.id_mm, 2)} mm ({fmt(p.id_in, 3)}")
            {data.tag ? ` | tag: ${data.tag}` : ''}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          <VerdictBadge status="SELECTED" label="Terpilih" />
          <VerdictBadge status={s.verdict.overall} />
        </div>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Kecepatan</div>
          <div className="kpi-value">
            {fmt(disp.velocity, 2)} <span className="kpi-unit">{u.velocity}</span>
          </div>
        </div>
        {disp.velocity_outlet !== null && disp.velocity_outlet !== undefined ? (
          <div className="kpi-card">
            <div className="kpi-label">Kecepatan outlet</div>
            <div className="kpi-value">
              {fmt(disp.velocity_outlet, 2)} <span className="kpi-unit">{u.velocity}</span>
            </div>
          </div>
        ) : null}
        <div className="kpi-card">
          <div className="kpi-label">Reynolds</div>
          <div className="kpi-value">
            {h.reynolds ? Number(h.reynolds).toExponential(2) : '-'}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">dP total</div>
          <div className="kpi-value">
            {fmt(disp.dp_total, 4)} <span className="kpi-unit">{u.dp}</span>
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Gradien</div>
          <div className="kpi-value">
            {fmt(disp.dp_per_100, 4)} <span className="kpi-unit">{u.dp_per_length}</span>
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">P outlet</div>
          <div className="kpi-value">
            {fmt(disp.p_outlet, 3)} <span className="kpi-unit">{u.pressure}</span>
          </div>
        </div>
        {h.mach_outlet !== null && h.mach_outlet !== undefined ? (
          <div className="kpi-card">
            <div className="kpi-label">Mach outlet</div>
            <div className="kpi-value">{fmt(h.mach_outlet, 4)}</div>
          </div>
        ) : null}
        {h.holdup_l !== undefined ? (
          <div className="kpi-card">
            <div className="kpi-label">Liquid holdup</div>
            <div className="kpi-value">{fmt(h.holdup_l, 4)}</div>
          </div>
        ) : null}
      </div>

      <h3 className="result-section-title">Kriteria</h3>
      <div className="lc-table-wrap">
        <table className="lc-table">
          <thead>
            <tr>
              <th>Check</th>
              <th className="num">Nilai</th>
              <th className="num">Batas</th>
              <th>Status</th>
              <th>Catatan</th>
            </tr>
          </thead>
          <tbody>
            {(s.verdict.checks ?? []).map((c, idx) => {
              const lim = [
                c.limit_low !== null ? `>= ${fmt(c.limit_low, 3)}` : null,
                c.limit_high !== null ? `<= ${fmt(c.limit_high, 3)}` : null,
              ]
                .filter(Boolean)
                .join(', ') || '-';
              return (
                <tr key={`${c.name}-${idx}`}>
                  <td>{c.name}</td>
                  <td className="num">
                    {fmt(c.value, 4)} {c.unit}
                  </td>
                  <td className="num">{lim}</td>
                  <td>
                    <VerdictBadge status={c.status} />
                  </td>
                  <td>{c.basis}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <h3 className="result-section-title">Rincian Pressure Drop</h3>
      <div className="lc-table-wrap">
        <table className="lc-table">
          <thead>
            <tr>
              <th>Komponen</th>
              <th className="num">{u.dp}</th>
              <th className="num">%</th>
            </tr>
          </thead>
          <tbody>
            {dpRows.map(([label, val]) =>
              val !== null && val !== undefined ? (
                <tr key={label}>
                  <td>{label}</td>
                  <td className="num">{fmt(val, 5)}</td>
                  <td className="num">
                    {dpTotalNonZero ? fmt((val / dpTotalNonZero) * 100, 1) : '-'}
                  </td>
                </tr>
              ) : null
            )}
            <tr className="is-selected">
              <td>Total</td>
              <td className="num">{fmt(disp.dp_total, 5)}</td>
              <td className="num">100</td>
            </tr>
          </tbody>
        </table>
      </div>

      {s.fittings && s.fittings.length > 0 ? (
        <details className="details-box">
          <summary>
            Rincian K-factor (Sum K = {fmt(s.k_total, 3)}, L_eq = {fmt(h.equivalent_length_m, 2)} m)
          </summary>
          <div className="lc-table-wrap" style={{ marginTop: 8 }}>
            <table className="lc-table">
              <thead>
                <tr>
                  <th>Fitting</th>
                  <th className="num">Qty</th>
                  <th className="num">K satuan</th>
                  <th className="num">K total</th>
                  <th className="num">L eq (m)</th>
                  <th>Basis</th>
                </tr>
              </thead>
              <tbody>
                {s.fittings.map((f, idx) => (
                  <tr key={`${f.label}-${idx}`}>
                    <td>{f.label}</td>
                    <td className="num">{f.quantity}</td>
                    <td className="num">{fmt(f.k_each, 4)}</td>
                    <td className="num">{fmt(f.k_total, 4)}</td>
                    <td className="num">{fmt(f.equivalent_length_m, 2)}</td>
                    <td>{f.basis}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      ) : null}

      {data.comparison && data.comparison.length > 1 ? (
        <>
          <h3 className="result-section-title">Tabel Banding Ukuran</h3>
          <div className="lc-table-wrap">
            <table className="lc-table">
              <thead>
                <tr>
                  <th>Ukuran</th>
                  <th className="num">ID (mm)</th>
                  <th className="num">v ({u.velocity})</th>
                  <th className="num">Re</th>
                  <th className="num">dP total ({u.dp})</th>
                  <th className="num">{u.dp_per_length}</th>
                  <th>Verdict</th>
                </tr>
              </thead>
              <tbody>
                {data.comparison.map((c) => (
                  <tr
                    key={c.pipe.label}
                    className={c.pipe.label === p.label ? 'is-selected' : undefined}
                  >
                    <td>{c.pipe.label}</td>
                    <td className="num">{fmt(c.pipe.id_mm, 2)}</td>
                    <td className="num">{fmt(c.display.velocity, 3)}</td>
                    <td className="num">
                      {c.hydraulics.reynolds ? Number(c.hydraulics.reynolds).toExponential(2) : '-'}
                    </td>
                    <td className="num">{fmt(c.display.dp_total, 4)}</td>
                    <td className="num">{fmt(c.display.dp_per_100, 4)}</td>
                    <td>
                      <VerdictBadge status={c.verdict.overall} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}

      {data.npsh ? (
        <>
          <h3 className="result-section-title">NPSH</h3>
          <NoticeBox
            variant={
              data.npsh.status === 'FAIL'
                ? 'err'
                : data.npsh.status === 'WARN'
                  ? 'warn'
                  : 'info'
            }
          >
            <VerdictBadge status={data.npsh.status} /> {data.npsh.message}
          </NoticeBox>
          <div className="lc-table-wrap">
            <table className="lc-table">
              <thead>
                <tr>
                  <th>Suku</th>
                  <th className="num">Nilai</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.npsh.terms).map(([k, v]) => (
                  <tr key={k}>
                    <td>{k.replace(/_/g, ' ')}</td>
                    <td className="num">{fmt(v, 4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}

      {data.pressure_design ? (
        <>
          <h3 className="result-section-title">Pressure Design ASME B31.3</h3>
          {data.pressure_design.error ? (
            <NoticeBox variant="err">{data.pressure_design.error}</NoticeBox>
          ) : (
            <NoticeBox variant={data.pressure_design.verdict === 'FAIL' ? 'err' : 'info'}>
              <VerdictBadge status={data.pressure_design.verdict} />{' '}
              {`t perlu ${fmt(data.pressure_design.display.t_pressure, 3)} ${data.pressure_design.display.units.wall}, `}
              {`T nominal perlu ${fmt(data.pressure_design.display.t_nominal_required, 3)} ${data.pressure_design.display.units.wall}, `}
              {`dinding terpasang ${fmt(data.pressure_design.display.selected_wall, 2)} ${data.pressure_design.display.units.wall} -> `}
              {`MAWP ${fmt(data.pressure_design.display.mawp, 2)} ${data.pressure_design.display.units.pressure}`}
              {data.pressure_design.suggested_schedule
                ? ` | schedule minimum memenuhi: Sch ${data.pressure_design.suggested_schedule}`
                : ''}
            </NoticeBox>
          )}
        </>
      ) : null}

      {data.insulation ? (
        <>
          <h3 className="result-section-title">Insulasi &amp; Rugi Panas</h3>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Rugi panas</div>
              <div className="kpi-value">
                {fmt(data.insulation.heat_loss_w_per_m, 1)} <span className="kpi-unit">W/m</span>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Suhu permukaan</div>
              <div className="kpi-value">
                {fmt(data.insulation.surface_temp_c, 1)} <span className="kpi-unit">C</span>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">h permukaan</div>
              <div className="kpi-value">
                {fmt(data.insulation.h_total, 2)} <span className="kpi-unit">W/m2K</span>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Tebal insulasi</div>
              <div className="kpi-value">
                {fmt(data.insulation.thickness_mm, 0)} <span className="kpi-unit">mm</span>
              </div>
            </div>
          </div>

          <NoticeBox variant={data.insulation.touch_status === 'PASS' ? 'info' : 'err'}>
            <VerdictBadge status={data.insulation.touch_status} /> {data.insulation.touch_message}
          </NoticeBox>
          <NoticeBox variant={data.insulation.cui_risk ? 'warn' : 'info'}>
            <VerdictBadge status={data.insulation.cui_risk ? 'WARN' : 'PASS'} label="CUI" />{' '}
            {data.insulation.cui_message}
          </NoticeBox>

          <div className="lc-table-wrap">
            <table className="lc-table">
              <thead>
                <tr>
                  <th>Lapisan</th>
                  <th className="num">R (m.K/W)</th>
                  <th className="num">T masuk (C)</th>
                  <th className="num">T keluar (C)</th>
                </tr>
              </thead>
              <tbody>
                {data.insulation.layers.map((layer) => (
                  <tr key={layer.label}>
                    <td>{layer.label}</td>
                    <td className="num">{fmt(layer.resistance, 4)}</td>
                    <td className="num">{fmt(layer.t_in_c, 1)}</td>
                    <td className="num">{fmt(layer.t_out_c, 1)}</td>
                  </tr>
                ))}
                <tr>
                  <td>
                    Permukaan (konv {fmt(data.insulation.h_convection, 2)} + rad{' '}
                    {fmt(data.insulation.h_radiation, 2)})
                  </td>
                  <td className="num">{fmt(data.insulation.surface_resistance, 4)}</td>
                  <td className="num">{fmt(data.insulation.surface_temp_c, 1)}</td>
                  <td className="num">{fmt(data.insulation.ambient_c, 1)}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <details className="details-box">
            <summary>Sensitivitas terhadap koefisien permukaan h</summary>
            <div className="lc-table-wrap" style={{ marginTop: 8 }}>
              <table className="lc-table">
                <thead>
                  <tr>
                    <th className="num">h (W/m2K)</th>
                    <th className="num">Rugi panas (W/m)</th>
                    <th className="num">Suhu permukaan (C)</th>
                  </tr>
                </thead>
                <tbody>
                  {data.insulation.sensitivity.map((item) => (
                    <tr key={item.h}>
                      <td className="num">{fmt(item.h, 0)}</td>
                      <td className="num">{fmt(item.heat_loss_w_per_m, 1)}</td>
                      <td className="num">{fmt(item.surface_temp_c, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="field-hint" style={{ marginTop: 6 }}>
              h yang dipakai: {fmt(data.insulation.h_total, 2)} W/m2K ({data.insulation.h_basis}).
              k insulasi: {data.insulation.k_basis}.
            </p>
          </details>
        </>
      ) : null}

      {data.support ? (
        <>
          <h3 className="result-section-title">Jarak Antar Support</h3>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Jarak maksimum</div>
              <div className="kpi-value">
                {fmt(data.support.display.span, 2)}{' '}
                <span className="kpi-unit">{data.support.display.units.length}</span>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Kriteria penentu</div>
              <div className="kpi-value">
                {data.support.governed_by === 'deflection' ? 'sag' : 'tegangan'}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Sag di bentang itu</div>
              <div className="kpi-value">
                {fmt(data.support.display.deflection_at_span_mm, 2)}{' '}
                <span className="kpi-unit">mm</span>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Tegangan di bentang itu</div>
              <div className="kpi-value">
                {fmt(data.support.display.stress_at_span, 1)}{' '}
                <span className="kpi-unit">{data.support.display.units.stress}</span>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Beban total</div>
              <div className="kpi-value">
                {fmt(data.support.load.total_kg_per_m, 1)} <span className="kpi-unit">kg/m</span>
              </div>
            </div>
          </div>

          <div className="lc-table-wrap">
            <table className="lc-table">
              <thead>
                <tr>
                  <th>Kriteria</th>
                  <th className="num">Bentang ({data.support.display.units.length})</th>
                  <th>Keterangan</th>
                </tr>
              </thead>
              <tbody>
                <tr className={data.support.governed_by === 'stress' ? 'is-selected' : undefined}>
                  <td>Tegangan bending</td>
                  <td className="num">{fmt(data.support.display.span_stress, 2)}</td>
                  <td>
                    L = sqrt({data.support.cm}*S*Z/w), S ={' '}
                    {fmt(data.support.display.allowable_stress, 1)}{' '}
                    {data.support.display.units.stress} ({data.support.stress_basis})
                  </td>
                </tr>
                <tr className={data.support.governed_by === 'deflection' ? 'is-selected' : undefined}>
                  <td>Defleksi (sag)</td>
                  <td className="num">{fmt(data.support.display.span_deflection, 2)}</td>
                  <td>
                    L = ({data.support.cd}*E*I*y/w)^(1/4), batas sag{' '}
                    {fmt(data.support.deflection_limit_m * 1000, 2)} mm
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <details className="details-box">
            <summary>Rincian beban dan penampang</summary>
            <div className="lc-table-wrap" style={{ marginTop: 8 }}>
              <table className="lc-table">
                <thead>
                  <tr>
                    <th>Suku</th>
                    <th className="num">Nilai</th>
                  </tr>
                </thead>
                <tbody>
                  <tr><td>Berat pipa (kg/m)</td><td className="num">{fmt(data.support.load.pipe_kg_per_m, 3)}</td></tr>
                  <tr><td>Berat isi (kg/m)</td><td className="num">{fmt(data.support.load.fluid_kg_per_m, 3)}</td></tr>
                  <tr><td>Berat insulasi (kg/m)</td><td className="num">{fmt(data.support.load.insulation_kg_per_m, 3)}</td></tr>
                  <tr><td>Total (kg/m)</td><td className="num">{fmt(data.support.load.total_kg_per_m, 3)}</td></tr>
                  <tr><td>w (N/m)</td><td className="num">{fmt(data.support.load.w_n_per_m, 3)}</td></tr>
                  <tr><td>I (cm4)</td><td className="num">{fmt(data.support.inertia_m4 * 1e8, 3)}</td></tr>
                  <tr><td>Z (cm3)</td><td className="num">{fmt(data.support.modulus_m3 * 1e6, 3)}</td></tr>
                </tbody>
              </table>
            </div>
            <p className="field-hint" style={{ marginTop: 6 }}>
              {data.support.beam_case_label} | isi: {data.support.fill_basis}
            </p>
          </details>
        </>
      ) : null}

      {data.fluid ? (
        <details className="details-box">
          <summary>Properti fluida &amp; basis perhitungan</summary>
          <div className="preview-strip">
            {[
              `${data.fluid.name} (${data.fluid.source})`,
              `fasa ${data.fluid.phase} | rho ${fmt(data.fluid.density, 4)} kg/m3 | mu ${fmt(data.fluid.viscosity_cP, 5)} cP | nu ${fmt(data.fluid.kinematic_viscosity_cSt, 4)} cSt`,
              `metode: ${h.method || h.correlation || '-'}`,
              `kekasaran: ${data.line.roughness_label}`,
              `panjang lurus ${fmt(data.line.length_m, 2)} m + L_eq ${fmt(h.equivalent_length_m, 2)} m = ${fmt(h.total_length_m, 2)} m`,
              `laju massa ${fmt(data.mass_flow_kg_s, 5)} kg/s`,
              '',
              data.basis_note,
            ].join('\n')}
          </div>
        </details>
      ) : null}

      {allWarnings.map((w, idx) => (
        <NoticeBox key={`${w}-${idx}`} variant="warn">
          {w}
        </NoticeBox>
      ))}
    </section>
  );
}
