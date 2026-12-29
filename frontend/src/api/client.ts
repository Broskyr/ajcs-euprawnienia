const BASE = '/api/v1';

function getCookie(name: string): string {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) {
    return decodeURIComponent(parts.pop()?.split(';').shift() || '');
  }
  return '';
}

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(status: number, message: string, data?: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };

  if (method !== 'GET' && method !== 'HEAD') {
    if (!(options.body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
    }
    const csrfToken = getCookie('csrftoken');
    if (csrfToken) {
      headers['X-CSRFToken'] = csrfToken;
    }
  }

  const response = await fetch(`${BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: 'include',
  });

  if (!response.ok) {
    let message = `Błąd serwera (${response.status})`;
    let data: unknown = null;
    try {
      data = await response.json();
      if (data && typeof data === 'object') {
        const obj = data as Record<string, unknown>;
        if (typeof obj.detail === 'string') {
          message = obj.detail;
        } else {
          const firstKey = Object.keys(obj)[0];
          const firstVal = obj[firstKey];
          if (Array.isArray(firstVal) && firstVal[0]) {
            message = String(firstVal[0]);
          } else if (typeof firstVal === 'string') {
            message = firstVal;
          }
        }
      }
    } catch {
      // ignore json parse errors
    }
    throw new ApiError(response.status, message, data);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}
