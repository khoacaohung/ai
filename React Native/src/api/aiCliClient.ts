/**
 * @explanation ../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat client)
 *
 * Streams the gateway's SSE chat response. React Native's fetch does not expose
 * a readable stream body, so we use XMLHttpRequest.onprogress and parse the
 * incremental responseText. Frames are `data: <json>\n\n` (matching the gateway
 * and the existing NextJS client). Non-200 responses are JSON error bodies.
 */
import { GATEWAY_BASE_URL } from '../config/gateway';

export interface ChatStreamParams {
  token: string;
  user: string;
  conversationId: string;
  message: string;
  cli: string;
  /** Optional base64 data URLs (data:image/*;base64,...) the gateway feeds to claude. */
  images?: string[];
  baseUrl?: string;
}

export interface ChatStreamHandlers {
  onToken: (token: string) => void;
  onDone: (fullResponse: string, sessionId?: string, error?: string) => void;
  onError: (message: string) => void;
}

const FRAME_SEP = '\n\n';
const DATA_PREFIX = 'data: ';

/** Start a streaming chat turn. Returns an abort function. */
export function streamChat(params: ChatStreamParams, handlers: ChatStreamHandlers): () => void {
  const baseUrl = params.baseUrl ?? GATEWAY_BASE_URL;
  const xhr = new XMLHttpRequest();
  let consumed = 0;
  let buffer = '';
  let done = false;

  const handleFrame = (frame: string): void => {
    const line = frame.split('\n').find((l) => l.startsWith(DATA_PREFIX));
    if (!line) return;
    let data: { token?: string; done?: boolean; full_response?: string; session_id?: string; error?: string };
    try {
      data = JSON.parse(line.slice(DATA_PREFIX.length));
    } catch {
      return; // partial/garbled frame; ignore
    }
    if (typeof data.token === 'string') handlers.onToken(data.token);
    if (data.done) {
      done = true;
      handlers.onDone(data.full_response ?? '', data.session_id, data.error);
    }
  };

  const pump = (): void => {
    const fresh = xhr.responseText.slice(consumed);
    consumed = xhr.responseText.length;
    buffer += fresh;
    const frames = buffer.split(FRAME_SEP);
    buffer = frames.pop() ?? '';
    for (const frame of frames) handleFrame(frame);
  };

  xhr.open('POST', `${baseUrl}/api/v2/ai-cli/chat`);
  xhr.setRequestHeader('Content-Type', 'application/json');
  if (params.token) xhr.setRequestHeader('Authorization', `Bearer ${params.token}`);
  xhr.onprogress = pump;
  xhr.onload = () => {
    if (xhr.status >= 400) {
      let message = `HTTP ${xhr.status}`;
      try {
        const body = JSON.parse(xhr.responseText);
        if (body && body.error) message = String(body.error);
      } catch {
        /* keep default */
      }
      handlers.onError(message);
      return;
    }
    pump();
    if (!done) handlers.onDone('', undefined, undefined);
  };
  xhr.onerror = () => handlers.onError('network error');
  xhr.send(
    JSON.stringify({
      user: params.user,
      conversation_id: params.conversationId,
      message: params.message,
      cli: params.cli,
      ...(params.images && params.images.length > 0 ? { images: params.images } : {}),
    }),
  );

  return () => {
    try {
      xhr.abort();
    } catch {
      /* no-op */
    }
  };
}
