/**
 * @explanation ../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat screen)
 *
 * Native chat screen talking to the AI CLI gateway over SSE. Text-only (Phase 1);
 * authenticated with a TOTP session token (Phase 2).
 */
import React, { useEffect, useRef } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { CliSelector } from '../components/chat/CliSelector';
import { Composer } from '../components/chat/Composer';
import { MessageBubble } from '../components/chat/MessageBubble';
import { useCliChat } from '../hooks/useCliChat';

export interface ChatScreenProps {
  token: string;
  user: string;
  onLogout: () => void;
}

export function ChatScreen({ token, user, onLogout }: ChatScreenProps): React.ReactElement {
  const { messages, streaming, isLoading, cli, setCli, error, send } = useCliChat(user, token);
  const scrollRef = useRef<ScrollView>(null);
  const insets = useSafeAreaInsets();

  useEffect(() => {
    scrollRef.current?.scrollToEnd({ animated: true });
  }, [messages, streaming]);

  return (
    <KeyboardAvoidingView
      style={styles.root}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <View style={[styles.header, { paddingTop: insets.top + 12 }]}>
        <View>
          <Text style={styles.title}>AI Assistant</Text>
          <Text style={styles.subtitle}>{user}</Text>
        </View>
        <Pressable onPress={onLogout} hitSlop={8}>
          <Text style={styles.logout}>Đăng xuất</Text>
        </Pressable>
      </View>

      <CliSelector value={cli} onChange={setCli} />

      <ScrollView ref={scrollRef} style={styles.list} contentContainerStyle={styles.listContent}>
        {messages.length === 0 && !streaming ? (
          <Text style={styles.empty}>Hỏi bất cứ điều gì. Tin nhắn sẽ chạy dần khi AI trả lời.</Text>
        ) : null}
        {messages.map((m) => (
          <MessageBubble key={m.id} role={m.role} content={m.content} images={m.images} />
        ))}
        {streaming ? <MessageBubble role="assistant" content={streaming} /> : null}
        {isLoading && !streaming ? <MessageBubble role="assistant" content="…" /> : null}
      </ScrollView>

      {error ? <Text style={styles.error}>⚠️ {error}</Text> : null}

      <View style={{ paddingBottom: insets.bottom }}>
        <Composer disabled={isLoading} onSend={send} />
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#FFFFFF' },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingTop: 48,
    paddingBottom: 10,
    backgroundColor: '#FFFFFF',
    borderBottomWidth: 1,
    borderBottomColor: '#F1F2F6',
  },
  title: { fontSize: 18, fontWeight: '700', color: '#0A0A0A' },
  subtitle: { fontSize: 12, color: '#01B81A', marginTop: 2 },
  logout: { fontSize: 13, color: '#8231D3', fontWeight: '600' },
  list: { flex: 1 },
  listContent: { paddingVertical: 12, paddingBottom: 24 },
  empty: { textAlign: 'center', color: '#9AA0A6', marginTop: 40, paddingHorizontal: 24 },
  error: { color: '#D7263D', paddingHorizontal: 16, paddingBottom: 6, fontSize: 13 },
});
