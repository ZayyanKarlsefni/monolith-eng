import React from 'react';

interface FieldSectionProps {
  legend: string;
  children: React.ReactNode;
  className?: string;
}

export function FieldSection({ legend, children, className = '' }: FieldSectionProps) {
  return (
    <fieldset className={`lc-fieldset ${className}`.trim()}>
      <legend className="lc-legend">{legend}</legend>
      {children}
    </fieldset>
  );
}
