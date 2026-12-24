// Run with: node --test tests/
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const { formatDuration, findDay, problemFor } = createRequire(import.meta.url)('../frontend/helpers.js');
const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');

test('formats call length', () => {
  assert.equal(formatDuration(0), '0:00');
  assert.equal(formatDuration(65_400), '1:05');
  assert.equal(formatDuration(600_000), '10:00');
});

test('finds the weekday to circle on the card', () => {
  assert.equal(findDay('Tuesday, December 29 at 2 PM'), 1);
  assert.equal(findDay('sat morning'), 5);
  assert.equal(findDay('Thurs at 4'), 3);
  assert.equal(findDay('Wednesday'), 2);
  assert.equal(findDay('the first Monday in May'), 0);
  assert.equal(findDay('December 29'), -1);
  assert.equal(findDay('Sunday'), -1);
  assert.equal(findDay(undefined), -1);
});

test('explains each kind of failure', () => {
  const named = (name) => Object.assign(new Error('x'), { name });
  assert.equal(problemFor(named('NotAllowedError')).code, 'micBlocked');
  assert.equal(problemFor(named('NotFoundError')).code, 'micMissing');
  assert.equal(problemFor(named('NotReadableError')).code, 'micBusy');
  assert.equal(problemFor(new Error('rateLimited')).code, 'rateLimited');
  assert.equal(problemFor(new TypeError('Failed to fetch')).code, 'connection');
});

test('every file the page loads exists and is routed on Vercel', () => {
  const routes = new Map(JSON.parse(read('vercel.json')).rewrites.map((r) => [r.source, r.destination]));
  const files = [...read('frontend/index.html').matchAll(/(?:src|href)="([^":]+\.(?:js|css))"/g)].map((m) => m[1]);
  assert.ok(files.length >= 4);
  for (const file of files) {
    assert.equal(routes.get(`/${file}`), `/frontend/${file}`);
    assert.ok(existsSync(new URL(`../frontend/${file}`, import.meta.url)));
  }
});

test('every element the script looks up is on the page', () => {
  const html = read('frontend/index.html');
  for (const [, id] of read('frontend/app.js').matchAll(/\$\('([\w-]+)'\)/g)) {
    assert.ok(html.includes(`id="${id}"`), `missing #${id}`);
  }
});
