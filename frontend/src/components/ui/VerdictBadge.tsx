import type { VerdictStatus } from '../../types/api';

interface VerdictBadgeProps {
  status: VerdictStatus | 'SELECTED';
  label?: string;
}

const BADGE_CONFIG: Record<
  VerdictStatus | 'SELECTED',
  { className: string; prefix: string; defaultText: string }
> = {
  SELECTED: { className: 'lc-badge-selected', prefix: '[★]', defaultText: 'SELECTED' },
  PASS: { className: 'lc-badge-pass', prefix: '[✓]', defaultText: 'PASS' },
  WARN: { className: 'lc-badge-warn', prefix: '[!]', defaultText: 'WARN' },
  FAIL: { className: 'lc-badge-fail', prefix: '[✕]', defaultText: 'FAIL' },
  ERROR: { className: 'lc-badge-fail', prefix: '[✕]', defaultText: 'ERROR' },
  NA: { className: 'lc-badge-info', prefix: '[-]', defaultText: 'NA' },
  INFO: { className: 'lc-badge-info', prefix: '[i]', defaultText: 'INFO' },
};

export function VerdictBadge({ status, label }: VerdictBadgeProps) {
  const cfg = BADGE_CONFIG[status] ?? BADGE_CONFIG.INFO;
  return (
    <span className={`lc-badge ${cfg.className}`}>
      <span aria-hidden="true">{cfg.prefix}</span>
      <span>{label ?? cfg.defaultText}</span>
    </span>
  );
}
