import { randomBytes } from 'node:crypto';
import { AccessToken, AgentDispatchClient } from 'livekit-server-sdk';

const ROOM_NAME = 'reception-room';
const AGENT_NAME = 'dental-receptionist';

function buildHeaders(contentType = 'application/json') {
  return {
    'access-control-allow-origin': '*',
    'access-control-allow-methods': 'GET, OPTIONS',
    'access-control-allow-headers': 'content-type',
    'cache-control': 'no-store',
    'content-type': contentType,
  };
}

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: buildHeaders(),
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
    if (request.method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: buildHeaders('text/plain; charset=utf-8'),
      });
    }

    if (request.method !== 'GET') {
      return jsonResponse({ error: 'Method not allowed' }, 405);
    }

    try {
      const livekitUrl = getRequiredEnv('LIVEKIT_URL');
      const livekitApiKey = getRequiredEnv('LIVEKIT_API_KEY');
      const livekitApiSecret = getRequiredEnv('LIVEKIT_API_SECRET');

      const identity = `patient-${randomBytes(3).toString('hex')}`;

      const accessToken = new AccessToken(livekitApiKey, livekitApiSecret, {
        identity,
        name: 'Caller',
      });
      accessToken.addGrant({
        roomJoin: true,
        room: ROOM_NAME,
        roomCreate: true,
        canPublish: true,
        canSubscribe: true,
      });

      const dispatchClient = new AgentDispatchClient(
        livekitUrl,
        livekitApiKey,
        livekitApiSecret
      );

      try {
        await dispatchClient.createDispatch(ROOM_NAME, AGENT_NAME);
      } catch (error) {
        console.warn('Agent dispatch skipped or failed:', error);
      }

      return jsonResponse({
        token: await accessToken.toJwt(),
        url: livekitUrl,
        room: ROOM_NAME,
      });
    } catch (error) {
      console.error('Failed to create LiveKit token:', error);
      return jsonResponse(
        {
          error: 'Failed to create token',
          detail: error instanceof Error ? error.message : 'Unknown error',
        },
        500
      );
    }
  },
};
