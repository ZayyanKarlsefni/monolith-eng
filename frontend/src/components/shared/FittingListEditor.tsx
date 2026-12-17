import type { FittingInput, MetaResponse } from '../../types/api';

export interface FittingRowState {
  id: string;
  key: string;
  quantity: string;
  beta: string;
  angleOrK: string;
}

export const SCHEDULES_ORDER = [
  '5S', '10S', '10', '20', '30', 'STD', '40S', '40', 'XS',
  '80S', '60', '80', '100', '120', '140', '160', 'XXS',
];

export function parseNumOrNull(raw: string): number | null {
  const s = raw.trim();
  if (!s) return null;
  const v = Number(s);
  return Number.isFinite(v) ? v : null;
}

export function serializeFittings(rows: FittingRowState[]): FittingInput[] {
  return rows
    .map((row) => {
      const qtyInt = parseInt(row.quantity || '1', 10);
      const isRed = row.key.startsWith('reducer_') || row.key.startsWith('expander_');
      const out: FittingInput = {
        key: row.key,
        quantity: Number.isFinite(qtyInt) ? qtyInt : 0,
      };
      const betaVal = parseNumOrNull(row.beta);
      const angVal = parseNumOrNull(row.angleOrK);
      if (isRed) {
        if (betaVal !== null) out.beta = betaVal;
        if (angVal !== null) out.angle_deg = angVal;
      } else if (angVal !== null) {
        out.k_override = angVal;
      }
      return out;
    })
    .filter((f) => f.quantity > 0);
}

interface FittingListEditorProps {
  meta: MetaResponse;
  rows: FittingRowState[];
  onChange: (next: FittingRowState[]) => void;
  addLabel?: string;
}

export function FittingListEditor({
  meta,
  rows,
  onChange,
  addLabel = '+ Tambah fitting',
}: FittingListEditorProps) {
  const groups = meta.fittings.reduce<Record<string, typeof meta.fittings>>((acc, item) => {
    (acc[item.group] ??= []).push(item);
    return acc;
  }, {});

  const updateRow = (id: string, patch: Partial<FittingRowState>) => {
    onChange(rows.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  };

  const addRow = () => {
    onChange([
      ...rows,
      {
        id: `fit-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        key: meta.fittings[0]?.key ?? 'elbow_90_lr',
        quantity: '1',
        beta: '',
        angleOrK: '',
      },
    ]);
  };

  const removeRow = (id: string) => {
    onChange(rows.filter((r) => r.id !== id));
  };

  return (
    <div>
      {rows.length > 0 ? (
        <div className="fitting-head" aria-hidden="true">
          <span>Jenis fitting</span>
          <span>Qty</span>
          <span>Beta</span>
          <span>Sudut/K</span>
          <span>Hapus</span>
        </div>
      ) : null}

      {rows.map((row) => (
        <div key={row.id} className="fitting-row">
          <select
            aria-label="Jenis fitting"
            value={row.key}
            onChange={(e) => updateRow(row.id, { key: e.target.value })}
          >
            {Object.entries(groups).map(([group, list]) => (
              <optgroup key={group} label={group}>
                {list.map((f) => (
                  <option key={f.key} value={f.key}>
                    {f.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>

          <input
            type="number"
            min="0"
            step="1"
            aria-label="Jumlah fitting"
            value={row.quantity}
            onChange={(e) => updateRow(row.id, { quantity: e.target.value })}
          />

          <input
            type="number"
            step="any"
            aria-label="Beta rasio diameter"
            placeholder="beta"
            value={row.beta}
            onChange={(e) => updateRow(row.id, { beta: e.target.value })}
          />

          <input
            type="number"
            step="any"
            aria-label="Sudut atau K override"
            placeholder="deg / K"
            value={row.angleOrK}
            onChange={(e) => updateRow(row.id, { angleOrK: e.target.value })}
          />

          <button
            type="button"
            className="btn btn-surface btn-sm"
            aria-label="Hapus baris fitting"
            onClick={() => removeRow(row.id)}
          >
            x
          </button>
        </div>
      ))}

      <button type="button" className="btn btn-surface btn-sm" onClick={addRow}>
        {addLabel}
      </button>
    </div>
  );
}
