import type { VerdictStatus } from '../../types/api';

interface VerdictBadgeProps {
  status: VerdictStatus | 'SELECTED';
  label?: string;
}

const BADGE_CONFIG: Record<
  VerdictStatus | 'SELECTED',
  { className: string; defaultText: string }
> = {
  SELECTED: { className: 'lc-badge-selected', defaultText: 'SELECTED' },
  PASS: { className: 'lc-badge-pass', defaultText: 'PASS' },
  WARN: { className: 'lc-badge-warn', defaultText: 'WARN' },
  FAIL: { className: 'lc-badge-fail', defaultText: 'FAIL' },
  ERROR: { className: 'lc-badge-fail', defaultText: 'ERROR' },
  NA: { className: 'lc-badge-info', defaultText: 'NA' },
  INFO: { className: 'lc-badge-info', defaultText: 'INFO' },
};

export function VerdictBadge({ status, label }: VerdictBadgeProps) {
  const cfg = BADGE_CONFIG[status] ?? BADGE_CONFIG.INFO;
  return (
    <span className={`lc-badge ${cfg.className}`}>
      <span>{label ?? cfg.defaultText}</span>
    </span>
  );
}
