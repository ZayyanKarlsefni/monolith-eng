import React from 'react';

interface NoticeBoxProps {
  variant?: 'info' | 'warn' | 'err';
  title?: string;
  children: React.ReactNode;
}

export function NoticeBox({ variant = 'info', title, children }: NoticeBoxProps) {
  const cls =
    variant === 'err'
      ? 'lc-notice lc-notice-err'
      : variant === 'warn'
        ? 'lc-notice lc-notice-warn'
        : 'lc-notice lc-notice-info';

  return (
    <div className={cls} role={variant === 'err' ? 'alert' : 'status'}>
      {title ? <strong className="notice-title">{title}: </strong> : null}
      {children}
    </div>
  );
}
