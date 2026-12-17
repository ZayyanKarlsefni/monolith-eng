interface PrintHeaderProps {
  moduleTitle: string;
  tag?: string | null;
  unitSystem: string;
  standardRef: string;
}

export function PrintHeader({
  moduleTitle,
  tag,
  unitSystem,
  standardRef,
}: PrintHeaderProps) {
  const dateStr = new Date().toLocaleDateString('id-ID', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
  });

  return (
    <div className="print-only print-datasheet-head">
      <div className="print-head-row">
        <div>
          <div className="print-brand">Pipe Engineering Toolkit - Lembar Perhitungan</div>
          <div className="print-module">{moduleTitle}</div>
        </div>
        <div className="print-meta">
          <div>Tag: {tag || '-'}</div>
          <div>Satuan: {unitSystem} | Tanggal: {dateStr}</div>
          <div>Acuan: {standardRef}</div>
        </div>
      </div>
    </div>
  );
}
