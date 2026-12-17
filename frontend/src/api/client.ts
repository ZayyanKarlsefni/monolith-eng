import type {
  ControlValveRequest,
  FluidPreview,
  LineRequest,
  MetaResponse,
  PumpRequest,
  ReliefRequest,
  SanitaryRequest,
  SizingRequest,
  SizingResponse,
  ThicknessRequest,
} from '../types/api';

interface ValidationItem {
  loc?: Array<string | number>;
  type?: string;
  msg?: string;
}

export function apiErrorMessage(data: unknown): string {
  const payload = data as { detail?: string | ValidationItem[] } | null;
  const detail = payload?.detail;
  if (detail == null) return 'Terjadi kesalahan yang tidak diketahui.';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const loc = (item.loc ?? []).filter(
          (x) => x !== 'body' && !/^\d+$/.test(String(x))
        );
        const field = loc.length ? loc.join(' -> ') : 'input';
        const type = item.type ?? '';
        const rawMsg = item.msg ?? 'tidak valid';
        let msg = rawMsg;
        if (
          type === 'missing' ||
          type === 'model_attributes_type' ||
          /required|none is not an allowed/i.test(rawMsg)
        ) {
          msg = 'wajib diisi';
        } else if (/valid number|valid float|valid integer|parsing/i.test(rawMsg)) {
          msg = 'harus berupa angka';
        }
        return `${field}: ${msg}`;
      })
      .join('; ');
  }
  return JSON.stringify(detail);
}

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(apiErrorMessage(data));
  }
  return data as T;
}

async function postJson<TReq, TRes>(url: string, body: TReq, signal?: AbortSignal): Promise<TRes> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  });
  return parseJsonOrThrow<TRes>(res);
}

export async function fetchMeta(signal?: AbortSignal): Promise<MetaResponse> {
  const res = await fetch('/api/meta', { signal });
  return parseJsonOrThrow<MetaResponse>(res);
}

export async function fetchFluidPreview(
  params: {
    name: string;
    pressure: number;
    pressure_unit: string;
    temperature: number;
    temperature_unit: string;
  },
  signal?: AbortSignal
): Promise<FluidPreview> {
  const query = new URLSearchParams({
    name: params.name,
    pressure: String(params.pressure),
    pressure_unit: params.pressure_unit,
    temperature: String(params.temperature),
    temperature_unit: params.temperature_unit,
  });
  const res = await fetch(`/api/fluid?${query.toString()}`, { signal });
  return parseJsonOrThrow<FluidPreview>(res);
}

export function runSizing(req: SizingRequest, signal?: AbortSignal) {
  return postJson<SizingRequest, SizingResponse>('/api/size', req, signal);
}

export function runLine(req: LineRequest, signal?: AbortSignal) {
  return postJson<LineRequest, any>('/api/line', req, signal);
}

export function runPump(req: PumpRequest, signal?: AbortSignal) {
  return postJson<PumpRequest, any>('/api/pump', req, signal);
}

export async function fetchCvMeta(signal?: AbortSignal) {
  const res = await fetch('/api/cv/meta', { signal });
  return parseJsonOrThrow<any>(res);
}

export function runCv(req: ControlValveRequest, signal?: AbortSignal) {
  return postJson<ControlValveRequest, any>('/api/cv', req, signal);
}

export async function fetchPsvMeta(signal?: AbortSignal) {
  const res = await fetch('/api/psv/meta', { signal });
  return parseJsonOrThrow<any>(res);
}

export function runPsv(req: ReliefRequest, signal?: AbortSignal) {
  return postJson<ReliefRequest, any>('/api/psv', req, signal);
}

export function runSanitary(req: SanitaryRequest, signal?: AbortSignal) {
  return postJson<SanitaryRequest, any>('/api/sanitary', req, signal);
}

export function runThickness(req: ThicknessRequest, signal?: AbortSignal) {
  return postJson<ThicknessRequest, any>('/api/thickness', req, signal);
}

export async function runBatch(file: File, defaults: Record<string, unknown>) {
  const fd = new FormData();
  fd.append('file', file);
  fd.append('defaults', JSON.stringify(defaults));
  const res = await fetch('/api/batch', { method: 'POST', body: fd });
  return parseJsonOrThrow<any>(res);
}

export async function exportBatch(results: unknown[], format: 'xlsx' | 'csv') {
  const res = await fetch('/api/batch/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ results, format }),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new Error(apiErrorMessage(data));
  }
  return res.blob();
}
