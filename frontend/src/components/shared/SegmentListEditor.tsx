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
  addLabel?: string;
}

export function SegmentListEditor({
  meta,
  rows,
  onChange,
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
      {rows.length > 0 ? (
        <div className="seg-legend" aria-hidden="true">
          <span>Name</span>
          <span>NPS</span>
          <span>Sch</span>
          <span>Length</span>
          <span>Elevation</span>
          <span>dP eq</span>
          <span>Roughness</span>
          <span>Remove</span>
        </div>
      ) : null}

      {rows.map((seg, idx) => (
        <div key={seg.id} className="seg-row">
          <div className="seg-head">
            <input
              type="text"
              aria-label={`Segment ${idx + 1} name`}
              placeholder={`Segment ${idx + 1}`}
              value={seg.name}
              onChange={(e) => updateSeg(seg.id, { name: e.target.value })}
            />
            <select
              aria-label={`Segment ${idx + 1} NPS`}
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
            <select
              aria-label={`Segment ${idx + 1} schedule`}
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
            <input
              type="number"
              step="any"
              aria-label={`Segment ${idx + 1} length`}
              placeholder="length"
              value={seg.length}
              onChange={(e) => updateSeg(seg.id, { length: e.target.value })}
            />
            <input
              type="number"
              step="any"
              aria-label={`Segment ${idx + 1} elevation`}
              placeholder="dz"
              value={seg.elevation}
              onChange={(e) => updateSeg(seg.id, { elevation: e.target.value })}
            />
            <input
              type="number"
              step="any"
              aria-label={`Segment ${idx + 1} equipment dP`}
              placeholder="dP eq"
              value={seg.equipmentDp}
              onChange={(e) => updateSeg(seg.id, { equipmentDp: e.target.value })}
            />
            <select
              aria-label={`Segment ${idx + 1} roughness`}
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
            <button
              type="button"
              className="btn btn-surface btn-sm"
              aria-label={`Remove segment ${idx + 1}`}
              onClick={() => removeSeg(seg.id)}
            >
              x
            </button>
          </div>

          <details className="details-box" style={{ marginTop: 8 }}>
            <summary>
              Segment fittings &amp; valves ({seg.fittings.length} rows)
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
