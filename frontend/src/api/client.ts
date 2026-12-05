import { auth } from '../firebase';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

export function resolveApiUrl(input: RequestInfo | URL): RequestInfo | URL {
  if (typeof input === 'string' && input.startsWith('/') && API_BASE_URL) {
    return `${API_BASE_URL}${input}`;
  }
  return input;
}

export class ApiClientError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(message: string, status: number, code = 'API_ERROR', details?: unknown) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export async function getFreshIdToken(forceRefresh = false): Promise<string | null> {
  const user = auth?.currentUser;
  if (!user) return null;
  try {
    return await user.getIdToken(forceRefresh);
  } catch {
    return null;
  }
}

/**
 * Centralized authenticated fetch wrapper.
 * Automatically attaches `Authorization: Bearer <Firebase ID token>` when signed in
 * and retries once with a forced token refresh if the backend responds with 401.
 */
export async function apiFetch(input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> {
  const buildHeaders = (token: string | null): Headers => {
    const headers = new Headers(init.headers);
    if (token && !headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${token}`);
    }
    if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    return headers;
  };

  const doFetch = async (token: string | null): Promise<Response> => {
    try {
      return await fetch(targetUrl, {
        ...init,
        headers: buildHeaders(token),
      });
    } catch {
      const targetDesc =
        API_BASE_URL || (typeof window !== 'undefined' ? window.location.origin : 'backend API');
      throw new ApiClientError(
        `Cannot reach backend API (${targetDesc}). The server may be waking up or returning 502 — check Render status/logs and retry.`,
        503,
        'BACKEND_UNREACHABLE'
      );
    }
  };

  const targetUrl = resolveApiUrl(input);
  const token = await getFreshIdToken(false);
  let response = await doFetch(token);

  if (response.status === 401 && auth?.currentUser) {
    const refreshedToken = await getFreshIdToken(true);
    if (refreshedToken) {
      response = await doFetch(refreshedToken);
    }
  }

  return response;
}

export async function apiJson<T = unknown>(
  input: RequestInfo | URL,
  init: RequestInit = {}
): Promise<T> {
  const response = await apiFetch(input, init);
  let payload: any = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok || (payload && payload.success === false)) {
    const errObj = payload?.error;
    throw new ApiClientError(
      errObj?.message || `Request failed with status ${response.status}`,
      response.status,
      errObj?.code || 'REQUEST_FAILED',
      errObj?.details
    );
  }

  return (payload?.data !== undefined ? payload.data : payload) as T;
}
