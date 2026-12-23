import type { MetaResponse, SegmentInput } from '../../types/api';
import {
  FittingListEditor,
  parseNumOrNull,
  SCHEDULES_ORDER,
  serializeFittings,
  type FittingRowState,
} from './FittingListEditor';

export interface SegmentRowState {
  id: string;
  name: string;
  nps: string;
  schedule: string;
  length: string;
  elevation: string;
  equipmentDp: string;
  roughnessMaterial: string;
  fittings: FittingRowState[];
}

export function serializeSegments(
  rows: SegmentRowState[],
  lenUnit: string,
  dpUnit: string
): SegmentInput[] {
  return rows
    .map((r) => {
      const lenVal = parseNumOrNull(r.length) ?? 0;
      const seg: SegmentInput = {
        name: r.name.trim() || null,
        nps: r.nps || null,
        schedule: r.schedule || null,
        length: { value: lenVal, unit: lenUnit },
        roughness_material: r.roughnessMaterial || null,
        fittings: serializeFittings(r.fittings),
      };
      const z = parseNumOrNull(r.elevation);
      if (z !== null && z !== 0) {
        seg.elevation_change = { value: z, unit: lenUnit };
      }
      const eq = parseNumOrNull(r.equipmentDp);
      if (eq !== null && eq !== 0) {
        seg.equipment_dp = { value: eq, unit: dpUnit };
      }
      return seg;
    })
    .filter((s) => s.length.value > 0);
}

interface SegmentListEditorProps {
  meta: MetaResponse;
  rows: SegmentRowState[];
  onChange: (next: SegmentRowState[]) => void;
  lenUnit?: string;
  dpUnit?: string;
  addLabel?: string;
}

export function SegmentListEditor({
  meta,
  rows,
  onChange,
  lenUnit = 'm',
  dpUnit = 'bar',
  addLabel = '+ Add segment',
}: SegmentListEditorProps) {
  const updateSeg = (id: string, patch: Partial<SegmentRowState>) => {
    onChange(rows.map((s) => (s.id === id ? { ...s, ...patch } : s)));
  };

  const addSeg = () => {
    onChange([
      ...rows,
      {
        id: `seg-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        name: '',
        nps: '',
        schedule: '',
        length: '50',
        elevation: '0',
        equipmentDp: '0',
        roughnessMaterial: '',
        fittings: [],
      },
    ]);
  };

  const removeSeg = (id: string) => {
    onChange(rows.filter((s) => s.id !== id));
  };

  return (
    <div>
      {rows.map((seg, idx) => (
        <div key={seg.id} className="seg-row">
          <div className="seg-row-top">
            <span className="seg-badge" aria-hidden="true">
              {String(idx + 1).padStart(2, '0')}
            </span>

            <div className="field-block">
              <label className="field-label" htmlFor={`${seg.id}-name`}>
                Segment Name
              </label>
              <input
                id={`${seg.id}-name`}
                type="text"
                placeholder={`Segment ${idx + 1}`}
                value={seg.name}
                onChange={(e) => updateSeg(seg.id, { name: e.target.value })}
              />
            </div>

            <button
              type="button"
              className="btn btn-surface btn-sm seg-remove-btn"
              aria-label={`Remove segment ${idx + 1}`}
              onClick={() => removeSeg(seg.id)}
            >
              Remove
            </button>
          </div>

          <div className="seg-row-metrics">
            <div className="field-block">
              <label className="field-label" htmlFor={`${seg.id}-nps`}>
                NPS
              </label>
              <select
                id={`${seg.id}-nps`}
                value={seg.nps}
                onChange={(e) => updateSeg(seg.id, { nps: e.target.value })}
              >
                <option value="">(auto)</option>
                {meta.nps.map((n) => (
                  <option key={n} value={n}>
                    {n}"
                  </option>
                ))}
              </select>
            </div>

            <div className="field-block">
              <label className="field-label" htmlFor={`${seg.id}-sch`}>
                Schedule
              </label>
              <select
                id={`${seg.id}-sch`}
                value={seg.schedule}
                onChange={(e) => updateSeg(seg.id, { schedule: e.target.value })}
              >
                <option value="">(default)</option>
                {SCHEDULES_ORDER.map((s) => (
                  <option key={s} value={s}>
                    Sch {s}
                  </option>
                ))}
              </select>
            </div>

            <div className="field-block">
              <label className="field-label" htmlFor={`${seg.id}-rough`}>
                Roughness
              </label>
              <select
                id={`${seg.id}-rough`}
                value={seg.roughnessMaterial}
                onChange={(e) => updateSeg(seg.id, { roughnessMaterial: e.target.value })}
              >
                <option value="">(default)</option>
                {Object.keys(meta.roughness).map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>

            <div className="field-block">
              <label className="field-label" htmlFor={`${seg.id}-len`}>
                Length ({lenUnit})
              </label>
              <input
                id={`${seg.id}-len`}
                type="number"
                step="any"
                placeholder="0"
                value={seg.length}
                onChange={(e) => updateSeg(seg.id, { length: e.target.value })}
              />
            </div>

            <div className="field-block">
              <label className="field-label" htmlFor={`${seg.id}-elev`}>
                Elevation ({lenUnit})
              </label>
              <input
                id={`${seg.id}-elev`}
                type="number"
                step="any"
                placeholder="0"
                value={seg.elevation}
                onChange={(e) => updateSeg(seg.id, { elevation: e.target.value })}
              />
            </div>

            <div className="field-block">
              <label className="field-label" htmlFor={`${seg.id}-dp`}>
                Equip. dP ({dpUnit})
              </label>
              <input
                id={`${seg.id}-dp`}
                type="number"
                step="any"
                placeholder="0"
                value={seg.equipmentDp}
                onChange={(e) => updateSeg(seg.id, { equipmentDp: e.target.value })}
              />
            </div>
          </div>

          <details className="details-box" style={{ marginTop: 8 }}>
            <summary>
              Segment fittings &amp; valves ({seg.fittings.length}{' '}
              {seg.fittings.length === 1 ? 'row' : 'rows'})
            </summary>
            <div style={{ marginTop: 6 }}>
              <FittingListEditor
                meta={meta}
                rows={seg.fittings}
                onChange={(next) => updateSeg(seg.id, { fittings: next })}
                addLabel="+ Add segment fitting"
              />
            </div>
          </details>
        </div>
      ))}

      <button type="button" className="btn btn-surface btn-sm" onClick={addSeg}>
        {addLabel}
      </button>
    </div>
  );
}
