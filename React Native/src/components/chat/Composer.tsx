/**
 * @explanation ../../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat UI)
 */
import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

export interface ComposerProps {
  disabled: boolean;
  onSend: (text: string) => void;
}

export function Composer({ disabled, onSend }: ComposerProps): React.ReactElement {
  const [text, setText] = useState('');

  const submit = (): void => {
    const value = text.trim();
    if (!value || disabled) return;
    onSend(value);
    setText('');
  };

  return (
    <View style={styles.bar}>
      <TextInput
        style={styles.input}
        value={text}
        onChangeText={setText}
        placeholder="Nhập tin nhắn..."
        placeholderTextColor="#9AA0A6"
        editable={!disabled}
        multiline
        onSubmitEditing={submit}
        blurOnSubmit={false}
      />
      <Pressable
        accessibilityLabel="send"
        style={[styles.send, disabled || !text.trim() ? styles.sendDisabled : null]}
        onPress={submit}
        disabled={disabled || !text.trim()}
      >
        <Text style={styles.sendText}>➤</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', alignItems: 'flex-end', padding: 8, paddingBottom: 16, borderTopWidth: 1, borderTopColor: '#ECECEC', backgroundColor: '#FFFFFF' },
  input: { flex: 1, maxHeight: 120, minHeight: 40, borderRadius: 12, backgroundColor: '#F5F6F8', paddingHorizontal: 14, paddingVertical: 8, fontSize: 15, color: '#1A1A1A' },
  send: { marginLeft: 8, width: 44, height: 44, borderRadius: 22, backgroundColor: '#5840FF', alignItems: 'center', justifyContent: 'center' },
  sendDisabled: { opacity: 0.4 },
  sendText: { color: '#FFFFFF', fontSize: 18 },
});
