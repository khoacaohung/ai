/**
 * @explanation ../../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat UI)
 */
import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

export interface MessageBubbleProps {
  role: 'user' | 'assistant';
  content: string;
}

export function MessageBubble({ role, content }: MessageBubbleProps): React.ReactElement {
  const isUser = role === 'user';
  return (
    <View style={[styles.row, isUser ? styles.rowUser : styles.rowAssistant]}>
      <View style={[styles.bubble, isUser ? styles.userBubble : styles.assistantBubble]}>
        <Text style={isUser ? styles.userText : styles.assistantText}>{content}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { width: '100%', marginVertical: 4, paddingHorizontal: 12, flexDirection: 'row' },
  rowUser: { justifyContent: 'flex-end' },
  rowAssistant: { justifyContent: 'flex-start' },
  bubble: { maxWidth: '82%', borderRadius: 14, paddingHorizontal: 14, paddingVertical: 10 },
  userBubble: { backgroundColor: '#5840FF', borderTopRightRadius: 2 },
  assistantBubble: { backgroundColor: '#F1F2F6', borderTopLeftRadius: 2 },
  userText: { color: '#FFFFFF', fontSize: 15 },
  assistantText: { color: '#1A1A1A', fontSize: 15 },
});
