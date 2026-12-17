import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchMeta } from '../api/client';
import type { MetaResponse } from '../types/api';

interface MetaContextValue {
  meta: MetaResponse | null;
  loading: boolean;
  error: string | null;
  reload: () => void;
}

const MetaContext = createContext<MetaContextValue | null>(null);

export function MetaProvider({ children }: { children: React.ReactNode }) {
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  const reload = useCallback(() => {
    setAttempt((n) => n + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchMeta(controller.signal)
      .then((data) => {
        setMeta(data);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        const msg = err instanceof Error ? err.message : 'Gagal memuat metadata server.';
        setError(msg);
        setLoading(false);
      });

    return () => controller.abort();
  }, [attempt]);

  return (
    <MetaContext.Provider value={{ meta, loading, error, reload }}>
      {children}
    </MetaContext.Provider>
  );
}

export function useMeta() {
  const ctx = useContext(MetaContext);
  if (!ctx) {
    throw new Error('useMeta harus dipakai di dalam MetaProvider.');
  }
  return ctx;
}
