import { useCallback, useEffect, useState } from 'react';

export function usePersistentState<T>(key: string, defaultValue: T) {
  const [state, setState] = useState<T>(() => {
    try {
      const raw = window.localStorage.getItem(key);
      if (raw !== null) {
        return JSON.parse(raw) as T;
      }
    } catch {
      // Ignore corrupt localStorage entries and fall back to defaults.
    }
    return defaultValue;
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(key, JSON.stringify(state));
    } catch {
      // Ignore quota errors so form interaction never blocks.
    }
  }, [key, state]);

  const reset = useCallback(() => {
    try {
      window.localStorage.removeItem(key);
    } catch {
      // Ignore storage removal errors.
    }
    setState(defaultValue);
  }, [key, defaultValue]);

  return [state, setState, reset] as const;
}
