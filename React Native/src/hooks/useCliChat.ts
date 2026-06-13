/**
 * @explanation ../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat state)
 *
 * Chat state + send loop over the gateway SSE client. One conversation per hook
 * instance (stable conversation id), multi-turn resume handled gateway-side.
 */
import { useCallback, useRef, useState } from 'react';

import { streamChat } from '../api/aiCliClient';
import { CliKind, DEFAULT_CLI, GATEWAY_TOKEN } from '../config/gateway';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
}

let counter = 0;
function nextId(role: string): string {
  counter += 1;
  return `${role}-${Date.now()}-${counter}`;
}

export function useCliChat(user: string) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [cli, setCli] = useState<CliKind>(DEFAULT_CLI);
  const [error, setError] = useState<string | null>(null);
  const conversationId = useRef<string>(`conv-${Date.now()}`).current;
  const abortRef = useRef<(() => void) | null>(null);

  const send = useCallback(
    (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || isLoading) return;
      setError(null);
      setMessages((prev) => [...prev, { id: nextId('u'), role: 'user', content: trimmed }]);
      setIsLoading(true);
      setStreaming('');
      let full = '';

      abortRef.current = streamChat(
        { token: GATEWAY_TOKEN, user, conversationId, message: trimmed, cli },
        {
          onToken: (token) => {
            full += token;
            setStreaming(full);
          },
          onDone: (fullResponse, _sessionId, errText) => {
            const content = errText ? `⚠️ ${errText}` : fullResponse || full;
            setMessages((prev) => [...prev, { id: nextId('a'), role: 'assistant', content }]);
            setStreaming('');
            setIsLoading(false);
            abortRef.current = null;
          },
          onError: (message) => {
            setError(message);
            setStreaming('');
            setIsLoading(false);
            abortRef.current = null;
          },
        },
      );
    },
    [isLoading, cli, user, conversationId],
  );

  const cancel = useCallback(() => {
    if (abortRef.current) abortRef.current();
    abortRef.current = null;
    setIsLoading(false);
    setStreaming('');
  }, []);

  return { messages, streaming, isLoading, cli, setCli, error, send, cancel };
}
