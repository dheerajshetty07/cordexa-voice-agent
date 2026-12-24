import { randomBytes } from 'node:crypto';
import { AccessToken, RoomAgentDispatch, RoomConfiguration } from 'livekit-server-sdk';

const ROOM_PREFIX = 'reception';
const AGENT_NAME = 'dental-receptionist';
import {
  ROOM_EMPTY_TIMEOUT_SECONDS,
  TOKEN_TTL_SECONDS,
  clientIp,
  isRateLimited,
  resolveOrigin,
} from '../lib/guards.mjs';

function buildHeaders(allowedOrigin = '', contentType = 'application/json') {
  const headers = {
    'cache-control': 'no-store',
    'content-type': contentType,
    'x-content-type-options': 'nosniff',
  };
  if (allowedOrigin) {
    headers['access-control-allow-origin'] = allowedOrigin;
    headers['access-control-allow-methods'] = 'GET, OPTIONS';
    headers['access-control-allow-headers'] = 'content-type';
    headers.vary = 'Origin';
  }
  return headers;
}

function jsonResponse(payload, status = 200, allowedOrigin = '', extraHeaders = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { ...buildHeaders(allowedOrigin), ...extraHeaders },
  });
}

function getRequiredEnv(name) {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  return value;
}

export default {
  async fetch(request) {
    const allowedOrigin = resolveOrigin(request);
    if (allowedOrigin === null) {
      return jsonResponse({ error: 'Origin not allowed' }, 403);
    }

    if (request.method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: buildHeaders(allowedOrigin, 'text/plain; charset=utf-8'),
      });
    }

    if (request.method !== 'GET') {
      return jsonResponse({ error: 'Method not allowed' }, 405, allowedOrigin);
    }

    if (isRateLimited(clientIp(request))) {
      return jsonResponse(
        { error: 'Too many requests. Please wait a minute and try again.' },
        429,
        allowedOrigin,
        { 'retry-after': '60' }
      );
    }

    try {
      const livekitUrl = getRequiredEnv('LIVEKIT_URL');
      const livekitApiKey = getRequiredEnv('LIVEKIT_API_KEY');
      const livekitApiSecret = getRequiredEnv('LIVEKIT_API_SECRET');

      const questionFirst = new URL(request.url, 'http://localhost').searchParams.get('start') === 'question';
      const suffix = randomBytes(4).toString('hex');
      const identity = `patient-${suffix}`;
      // Unique room per call: callers never share a room or hear stale agents.
      const roomName = `${ROOM_PREFIX}-${suffix}`;

      const accessToken = new AccessToken(livekitApiKey, livekitApiSecret, {
        identity,
        name: 'Caller',
        ttl: TOKEN_TTL_SECONDS,
        // The visitor tapped a question: Maya answers it instead of greeting first.
        ...(questionFirst && { attributes: { 'call.question_first': 'true' } }),
      });
      accessToken.addGrant({
        roomJoin: true,
        room: roomName,
        roomCreate: true,
        canPublish: true,
        canSubscribe: true,
      });

      // Dispatch Maya via the token: LiveKit sends her the instant the caller
      // joins. emptyTimeout/maxParticipants stop stale or shared rooms.
      accessToken.roomConfig = new RoomConfiguration({
        emptyTimeout: ROOM_EMPTY_TIMEOUT_SECONDS,
        maxParticipants: 3, // caller + Maya (+1 spare for reconnects)
        agents: [new RoomAgentDispatch({ agentName: AGENT_NAME })],
      });

      return jsonResponse(
        {
          token: await accessToken.toJwt(),
          url: livekitUrl,
          room: roomName,
        },
        200,
        allowedOrigin
      );
    } catch (error) {
      console.error('Failed to create LiveKit token:', error);
      return jsonResponse({ error: 'Failed to create token' }, 500, allowedOrigin);
    }
  },
};
