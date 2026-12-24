// REST client, undoable mutation helper, photo links, and SSE live stream.
// Browser sessions authenticate via the HttpOnly kts cookie and send X-Katori: 1 on writes.

export class ApiError extends Error {
  constructor(status, detail, code = null) {
    super(detail || "Something went wrong.");
    this.status = status;
    this.code = code;
  }
}

export class NetworkError extends Error {
  constructor() {
    super("Can't reach the server. Trying again…");
    this.offline = true;
  }
}

let onAuthLost = null;
let onReachable = null;
export function setApiHooks({ authLost, reachable } = {}) {
  onAuthLost = authLost || null;
  onReachable = reachable || null;
}

export async function request(path, { method = "GET", body, form, raw = false } = {}) {
  const headers = { "X-Katori": "1" };
  let payload;
  if (form !== undefined) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch("/api/v1" + path, {
      method,
      headers,
      body: payload,
      credentials: "same-origin",
    });
  } catch {
    onReachable?.(false);
    throw new NetworkError();
  }

  onReachable?.(true);

  if (res.status === 401 && !path.startsWith("/auth/")) {
    onAuthLost?.();
    throw new ApiError(401, "Please sign in.");
  }

  const changeIdHeader = res.headers.get("X-Change-Id");
  const changeId = changeIdHeader ? Number(changeIdHeader) : null;

  if (!res.ok) {
    let detail = res.statusText || "Request failed.";
    let code = null;
    try {
      const json = await res.json();
      if (typeof json.detail === "string") detail = json.detail;
      else if (Array.isArray(json.detail) && json.detail[0]?.msg) detail = json.detail[0].msg;
      if (typeof json.code === "string") code = json.code;
    } catch {
      // keep status text
    }
    throw new ApiError(res.status, detail, code);
  }

  if (raw) return { data: res, changeId, status: res.status };
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("json") ? await res.json() : await res.text();
  return { data, changeId, status: res.status };
}

export const get = async (path) => (await request(path)).data;
export const post = async (path, body = {}) => request(path, { method: "POST", body });
export const postForm = async (path, form) => request(path, { method: "POST", form });
export const patch = async (path, body = {}) => request(path, { method: "PATCH", body });
export const put = async (path, body = {}) => request(path, { method: "PUT", body });
export const del = async (path) => request(path, { method: "DELETE" });

export function photoUrl(photo, size = "card") {
  if (!photo) return null;
  if (photo.links && photo.links[size]) return photo.links[size];
  if (photo.id != null) return `/api/v1/photos/${encodeURIComponent(photo.id)}/${size}`;
  return null;
}

// Single EventSource for live updates; reconnects automatically through browser EventSource.
const listeners = new Map();
let source = null;
let connected = false;
let everConnected = false;

function dispatch(ev) {
  for (const key of [ev.type, "*"]) {
    for (const fn of listeners.get(key) || []) {
      try { fn(ev); } catch (err) { console.error(err); }
    }
  }
}

export const live = {
  on(type, fn) {
    if (!listeners.has(type)) listeners.set(type, new Set());
    listeners.get(type).add(fn);
    return () => listeners.get(type)?.delete(fn);
  },
  start() {
    if (source) return;
    source = new EventSource("/api/v1/stream");
    source.onopen = () => {
      const reconnected = everConnected && !connected;
      connected = true;
      everConnected = true;
      onReachable?.(true);
      dispatch({ type: reconnected ? "reconnected" : "connected" });
    };
    source.onerror = () => {
      if (connected || !everConnected) {
        connected = false;
        dispatch({ type: "disconnected" });
      }
    };
    source.onmessage = (msg) => {
      try {
        const parsed = JSON.parse(msg.data);
        dispatch(parsed);
      } catch (err) {
        console.warn("Bad stream message", err);
      }
    };
  },
  stop() {
    source?.close();
    source = null;
    connected = false;
    everConnected = false;
  },
  get connected() { return connected; },
};
