import { useId } from 'react';

interface QuantityFieldProps {
  label: string;
  hint?: string;
  value: string;
  onValueChange: (next: string) => void;
  unit: string;
  onUnitChange: (next: string) => void;
  units: string[];
  placeholder?: string;
  step?: string;
  min?: string;
  max?: string;
  disabled?: boolean;
}

export function QuantityField({
  label,
  hint,
  value,
  onValueChange,
  unit,
  onUnitChange,
  units,
  placeholder,
  step = 'any',
  min,
  max,
  disabled,
}: QuantityFieldProps) {
  const inputId = useId();
  const unitId = useId();

  return (
    <div className="field-block">
      <label className="field-label" htmlFor={inputId}>
        <span>{label}</span>
        {hint ? <span className="field-hint"> ({hint})</span> : null}
      </label>
      <div className="qty-row">
        <input
          id={inputId}
          type="number"
          step={step}
          min={min}
          max={max}
          value={value}
          placeholder={placeholder}
          disabled={disabled}
          onChange={(e) => onValueChange(e.target.value)}
        />
        <select
          id={unitId}
          aria-label={`Satuan ${label}`}
          value={unit}
          disabled={disabled}
          onChange={(e) => onUnitChange(e.target.value)}
        >
          {units.map((u) => (
            <option key={u} value={u}>
              {u}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
