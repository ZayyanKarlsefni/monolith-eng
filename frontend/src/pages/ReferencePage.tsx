import { NoticeBox } from '../components/ui/NoticeBox';

const BASIS_ROWS: Array<[string, string]> = [
  ['Dimensi pipa (OD, wall, ID)', 'ASME B36.10M (carbon/alloy), ASME B36.19M (stainless, schedule S)'],
  ['Friction factor', 'Colebrook-White (turbulen), 64/Re (laminar), interpolasi zona kritis Re 2000-4000'],
  ['Pressure drop pipa lurus', 'Darcy-Weisbach'],
  ['Fitting & valve', 'Crane TP-410, K = (L/D) * f_T; reducer/expander memakai rumus geometrik Crane'],
  ['Aliran gas / steam', 'Persamaan aliran isotermal dengan deteksi choked flow dan Mach number'],
  ['Aliran dua-fasa', 'Beggs & Brill (1973) + koreksi Payne (1979); alternatif Lockhart-Martinelli/Chisholm dan homogeneous no-slip'],
  ['Kecepatan erosional', 'API RP 14E, Ve = C / sqrt(rho)'],
  ['Properti fluida', 'CoolProp (air dan steam memakai IAPWS-95)'],
  ['Batas kecepatan & dP', 'Ludwig Vol. 1, GPSA Section 17, Perry Section 6 (default praktik industri, bukan persyaratan kode)'],
  ['Line multi-segmen', 'Marching segmen demi segmen; untuk gas densitas diperbarui dari tekanan lokal secara isotermal'],
  ['Pump hydraulics', 'TDH = dP/(rho*g) + dz + rugi gesekan suction & discharge; margin motor API STD 610; POR 80-110% BEP'],
  ['Control valve', 'IEC 60534-2-1: Kv dari definisi air pada dP 1 bar, faktor Y, faktor Fp, deteksi choked, kavitasi, dan flashing'],
  ['PSV sizing', 'API STD 520 Part I & II, orifice API STD 526, API STD 521 kebakaran & backpressure flare, serta HEM numerik dua-fasa'],
  ['NPSH margin', 'Hydraulic Institute / API 610: margin minimum = max(1.0 m, 10% NPSHr)'],
  ['Wall thickness & flange', 'ASME B31.3 para. 304.1.2(a), koefisien Y Table 304.1.1, bend para. 304.2.1, hydrotest para. 345.4.2, flange ASME B16.5'],
  ['Support & insulasi', 'Teori balok (defleksi & tegangan bending) serta konduksi silinder radial + radiasi + cek CUI'],
];

export function ReferencePage() {
  return (
    <div>
      <div className="page-head">
        <div>
          <h1>09. Referensi &amp; Batasan</h1>
          <p className="page-head-sub">
            Dasar persamaan, acuan standar teknik, dan asumsi perhitungan pada seluruh modul.
          </p>
        </div>
      </div>

      <section className="lc-panel">
        <h2 className="panel-title">Dasar Perhitungan &amp; Acuan</h2>
        <div className="lc-table-wrap">
          <table className="lc-table">
            <thead>
              <tr>
                <th>Aspek</th>
                <th>Acuan</th>
              </tr>
            </thead>
            <tbody>
              {BASIS_ROWS.map(([aspect, ref]) => (
                <tr key={aspect}>
                  <td style={{ width: '30%', fontWeight: 'var(--weight-medium)' }}>{aspect}</td>
                  <td>{ref}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div style={{ marginTop: 18 }}>
          <NoticeBox variant="info" title="Yang perlu diluruskan soal ASME">
            ASME B31.1 dan B31.3 tidak mengatur pemilihan ukuran pipa berdasarkan hidraulik. Kode
            tersebut mengatur pressure design (ketebalan dinding, rating, dan tegangan). Batas
            kecepatan dan pressure drop berasal dari praktik industri dan wajib diverifikasi terhadap
            piping specification proyek Anda.
          </NoticeBox>

          <NoticeBox variant="warn" title="Batasan yang harus disadari">
            <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
              <li>
                Modul Pipe Sizing satu line memakai satu segmen seragam pada kondisi inlet. Untuk
                line bercabang atau perubahan diameter, gunakan modul Line Multi-Segmen.
              </li>
              <li>
                Korelasi dua-fasa bersifat empiris dengan ketidakpastian tipikal +-20-50% pada dP.
                Hasilnya adalah screening, bukan pengganti simulator multiphase.
              </li>
              <li>
                Aliran gas diasumsikan isotermal. Untuk ekspansi cepat atau line terisolasi penuh,
                aliran mendekati adiabatik.
              </li>
              <li>
                Allowable stress material berstatus indicative di <code>data/allowable_stress.json</code>{' '}
                wajib diverifikasi terhadap ASME B31.3 Table A-1 edisi proyek.
              </li>
            </ul>
          </NoticeBox>
        </div>
      </section>
    </div>
  );
}
