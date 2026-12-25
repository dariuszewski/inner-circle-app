export type RequestOptions = {
  // all REST methods
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  // request headers (e.g., "Content-Type", "Authorization")
  headers?: Record<string, string>;
  // request body (object → JSON; FormData/URLSearchParams passed through)
  body?: unknown;
  // query parameters (appended to URL), there can be many and of different types
  params?: Record<
    string,
    string | number | boolean | (string | number)[] | null | undefined
  >;
  // authentication token (e.g., Bearer token)
  token?: string;
  // abort signal for cancelling the request
  signal?: AbortSignal;
};

// api error, enables checking error status code via error.status
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// FastAPI returns `detail` as a string, or as a list of validation errors (422)
async function parseApiError(response: Response): Promise<ApiError> {
  let message = response.statusText || `Request failed (${response.status})`;
  try {
    const body = await response.json();
    if (typeof body?.detail === "string") {
      message = body.detail;
    } else if (typeof body?.detail?.[0]?.msg === "string") {
      message = body.detail[0].msg;
    }
  } catch {
    // body was not JSON, keep the fallback message
  }
  return new ApiError(response.status, message);
}

async function fetchApi<T>(url: string, options: RequestOptions): Promise<T> {
  // destructure options with default values
  const { method = "GET", headers = {}, body, params, token, signal } = options;

  // construct the full URL with query parameters if provided
  const fullUrl = new URL(url, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value === null || value === undefined) return;
      // arrays become repeated keys (?authors=1&authors=2)
      if (Array.isArray(value)) {
        value.forEach((item) => fullUrl.searchParams.append(key, String(item)));
      } else {
        fullUrl.searchParams.set(key, String(value));
      }
    });
  }

  // set content type
  const isRawBody =
    body instanceof FormData ||
    body instanceof URLSearchParams ||
    body instanceof Blob ||
    body instanceof ArrayBuffer;
  const isJsonBody = body !== undefined && !isRawBody;

  // construct the full headers for the request
  const fullHeaders = {
    Accept: "application/json",
    // deconstruct headers passed in options and merge with defaults
    ...headers,
    ...(isJsonBody ? { "Content-Type": "application/json" } : {}),
    // set Authorization header if token is provided
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  let response: Response;
  try {
    response = await fetch(fullUrl.toString(), {
      method,
      headers: fullHeaders,
      body: isJsonBody ? JSON.stringify(body) : (body as BodyInit | undefined),
      signal,
    });
  } catch (error) {
    // fetch rejects with a TypeError when the request cannot be completed at all
    if (error instanceof TypeError) {
      throw new Error("Network error. Please check your connection.", {
        cause: error,
      });
    }
    throw error;
  }

  // handle HTTP errors based on response status and body
  if (!response.ok) {
    throw await parseApiError(response);
  }

  // 204 and other empty responses have no JSON to parse
  const text = await response.text();
  if (!text) {
    return undefined as T;
  }

  try {
    return JSON.parse(text) as T;
  } catch (error) {
    throw new Error("Failed to parse response JSON.", { cause: error });
  }
}

// API client with helper methods for HTTP requests (GET, POST, PUT, PATCH, DELETE)
const api = {
  get<T>(url: string, options: RequestOptions = {}): Promise<T> {
    return fetchApi<T>(url, { ...options, method: "GET" });
  },
  post<T>(url: string, options: RequestOptions = {}): Promise<T> {
    return fetchApi<T>(url, { ...options, method: "POST" });
  },
  put<T>(url: string, options: RequestOptions = {}): Promise<T> {
    return fetchApi<T>(url, { ...options, method: "PUT" });
  },
  patch<T>(url: string, options: RequestOptions = {}): Promise<T> {
    return fetchApi<T>(url, { ...options, method: "PATCH" });
  },
  delete<T>(url: string, options: RequestOptions = {}): Promise<T> {
    return fetchApi<T>(url, { ...options, method: "DELETE" });
  },
};
export default api;
