// ─── Guardrails (override with env vars on Vercel) ──────────────────────────
// ALLOWED_ORIGINS: comma-separated extra origins allowed to call this API.
//   The site's own origin is always allowed; leave empty for same-origin only.
// RATE_LIMIT_PER_MINUTE: max token requests per client IP per minute.
// TOKEN_TTL_SECONDS: how long a token can be used to join.
// ROOM_EMPTY_TIMEOUT_SECONDS: close an empty room quickly (stops stale rooms).
export const ALLOWED_ORIGINS = (process.env.ALLOWED_ORIGINS || '')
  .split(',')
  .map((o) => o.trim())
  .filter(Boolean);
export const RATE_LIMIT_PER_MINUTE = Number(process.env.RATE_LIMIT_PER_MINUTE) || 10;
export const TOKEN_TTL_SECONDS = Number(process.env.TOKEN_TTL_SECONDS) || 600;
export const ROOM_EMPTY_TIMEOUT_SECONDS = Number(process.env.ROOM_EMPTY_TIMEOUT_SECONDS) || 15;

// Best-effort limiter: memory is per serverless instance, so it slows abuse
// but is not a hard global cap. See docs/02-guides/deployment-and-guardrails.md.
const hits = new Map();

export function isRateLimited(ip, now = Date.now()) {
  const windowStart = now - 60_000;
  const recent = (hits.get(ip) || []).filter((t) => t > windowStart);
  if (recent.length >= RATE_LIMIT_PER_MINUTE) {
    hits.set(ip, recent);
    return true;
  }
  recent.push(now);
  hits.set(ip, recent);
  if (hits.size > 5000) {
    for (const [key, times] of hits) {
      if (!times.some((t) => t > windowStart)) hits.delete(key);
    }
  }
  return false;
}

export function resetRateLimiter() {
  hits.clear();
}

export function clientIp(request) {
  const forwarded = request.headers.get('x-forwarded-for');
  if (forwarded) return forwarded.split(',')[0].trim();
  return request.headers.get('x-real-ip') || 'unknown';
}

// Returns the origin to echo in CORS headers, '' for none, or null if blocked.
export function resolveOrigin(request) {
  const origin = request.headers.get('origin');
  if (!origin) return ''; // same-origin fetches / curl send no Origin
  const host = request.headers.get('host');
  let sameOrigin = false;
  try {
    sameOrigin = new URL(origin).host === host;
  } catch {
    return null;
  }
  if (sameOrigin) return '';
  return ALLOWED_ORIGINS.includes(origin) ? origin : null;
}

