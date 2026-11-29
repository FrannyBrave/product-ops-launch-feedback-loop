export async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  // Spread caller options first so the merged headers below are not overwritten by options.headers.
  const res = await fetch(path, {
    ...options,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export function fmtUsd(val: number | null | undefined): string {
  if (val == null || Number.isNaN(val)) return '—';
  if (Math.abs(val) >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
  if (Math.abs(val) >= 1_000) return `$${Math.round(val).toLocaleString()}`;
  return `$${val.toFixed(2)}`;
}

export function fmtPct(val: number | null | undefined, digits = 1): string {
  if (val == null || Number.isNaN(val)) return '—';
  return `${(val * 100).toFixed(digits)}%`;
}
