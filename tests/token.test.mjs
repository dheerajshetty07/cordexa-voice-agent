// Run with: node --test tests/
import test from 'node:test';
import assert from 'node:assert/strict';

process.env.LIVEKIT_URL = 'wss://example.livekit.cloud';
process.env.LIVEKIT_API_KEY = 'testkey';
process.env.LIVEKIT_API_SECRET = 's'.repeat(40);
process.env.ALLOWED_ORIGINS = 'https://allowed.example';
process.env.RATE_LIMIT_PER_MINUTE = '3';

const { default: handler } = await import('../api/token.mjs');
const { resetRateLimiter } = await import('../lib/guards.mjs');

const get = (headers = {}) =>
  handler.fetch(new Request('http://demo.test/api/token', { headers: { host: 'demo.test', ...headers } }));
const decode = (jwt) => JSON.parse(Buffer.from(jwt.split('.')[1], 'base64url').toString());

test.beforeEach(() => resetRateLimiter());

test('issues a token with a unique room and Maya dispatch', async () => {
  const a = await (await get({ 'x-forwarded-for': '1.1.1.1' })).json();
  const b = await (await get({ 'x-forwarded-for': '1.1.1.2' })).json();
  assert.notEqual(a.room, b.room);
  const claims = decode(a.token);
  assert.equal(claims.video.room, a.room);
  assert.equal(claims.roomConfig.agents[0].agentName, 'dental-receptionist');
  assert.equal(claims.roomConfig.maxParticipants, 3);
  const ttl = claims.exp - Math.floor(Date.now() / 1000);
  assert.ok(ttl > 0 && ttl <= 600, `unexpected ttl ${ttl}`);
});

test('rate limits per IP', async () => {
  for (let i = 0; i < 3; i++) assert.equal((await get({ 'x-forwarded-for': '9.9.9.9' })).status, 200);
  const blocked = await get({ 'x-forwarded-for': '9.9.9.9' });
  assert.equal(blocked.status, 429);
  assert.equal(blocked.headers.get('retry-after'), '60');
  assert.equal((await get({ 'x-forwarded-for': '8.8.8.8' })).status, 200);
});

test('blocks unknown origins, allows same-origin and allowlisted', async () => {
  assert.equal((await get({ origin: 'https://evil.example' })).status, 403);
  const same = await get({ origin: 'http://demo.test' });
  assert.equal(same.status, 200);
  assert.equal(same.headers.get('access-control-allow-origin'), null);
  const ok = await get({ origin: 'https://allowed.example' });
  assert.equal(ok.headers.get('access-control-allow-origin'), 'https://allowed.example');
});

test('rejects non-GET methods', async () => {
  const res = await handler.fetch(new Request('http://demo.test/api/token', { method: 'POST', headers: { host: 'demo.test' } }));
  assert.equal(res.status, 405);
});

test('marks calls that start with a tapped question', async () => {
  const claims = async (path) => {
    const res = await handler.fetch(new Request(`http://demo.test${path}`, { headers: { host: 'demo.test' } }));
    return decode((await res.json()).token);
  };
  assert.deepEqual((await claims('/api/token?start=question')).attributes, { 'call.question_first': 'true' });
  assert.equal((await claims('/api/token')).attributes?.['call.question_first'], undefined);
});
