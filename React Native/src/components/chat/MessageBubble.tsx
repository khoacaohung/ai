/**
 * @explanation ../../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat UI)
 */
import React from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';

export interface MessageBubbleProps {
  role: 'user' | 'assistant';
  content: string;
  images?: string[];
}

export function MessageBubble({ role, content, images }: MessageBubbleProps): React.ReactElement {
  const isUser = role === 'user';
  const hasImages = !!images && images.length > 0;
  return (
    <View style={[styles.row, isUser ? styles.rowUser : styles.rowAssistant]}>
      <View style={[styles.bubble, isUser ? styles.userBubble : styles.assistantBubble]}>
        {hasImages ? (
          <View style={styles.images}>
            {images!.map((uri, idx) => (
              <Image key={`${idx}-${uri.slice(-12)}`} source={{ uri }} style={styles.image} />
            ))}
          </View>
        ) : null}
        {content.length > 0 ? (
          <Text style={isUser ? styles.userText : styles.assistantText}>{content}</Text>
        ) : null}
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
  images: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 6 },
  image: { width: 140, height: 140, borderRadius: 10, backgroundColor: 'rgba(255,255,255,0.25)' },
});
