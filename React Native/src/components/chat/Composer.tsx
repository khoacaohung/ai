/**
 * @explanation ../../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat UI)
 */
import React, { useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { MAX_IMAGES, captureImageAsDataUrl, pickImagesAsDataUrls } from '../../utils/imagePicker';

export interface ComposerProps {
  disabled: boolean;
  onSend: (text: string, images: string[]) => void;
}

export function Composer({ disabled, onSend }: ComposerProps): React.ReactElement {
  const [text, setText] = useState('');
  const [images, setImages] = useState<string[]>([]);
  const [picking, setPicking] = useState(false);

  const atLimit = images.length >= MAX_IMAGES;
  const canSend = (!!text.trim() || images.length > 0) && !disabled && !picking;

  const submit = (): void => {
    if (!canSend) return;
    onSend(text.trim(), images);
    setText('');
    setImages([]);
  };

  const addFromLibrary = async (): Promise<void> => {
    if (picking || disabled || atLimit) return;
    setPicking(true);
    try {
      const picked = await pickImagesAsDataUrls(images.length);
      if (picked.length) setImages((prev) => [...prev, ...picked].slice(0, MAX_IMAGES));
    } finally {
      setPicking(false);
    }
  };

  const addFromCamera = async (): Promise<void> => {
    if (picking || disabled || atLimit) return;
    setPicking(true);
    try {
      const shot = await captureImageAsDataUrl();
      if (shot) setImages((prev) => [...prev, shot].slice(0, MAX_IMAGES));
    } finally {
      setPicking(false);
    }
  };

  const removeImage = (idx: number): void =>
    setImages((prev) => prev.filter((_, i) => i !== idx));

  return (
    <View style={styles.wrap}>
      {images.length > 0 ? (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          style={styles.thumbs}
          contentContainerStyle={styles.thumbsContent}
        >
          {images.map((uri, idx) => (
            <View key={`${idx}-${uri.slice(-12)}`} style={styles.thumbBox}>
              <Image source={{ uri }} style={styles.thumb} />
              <Pressable
                style={styles.thumbRemove}
                onPress={() => removeImage(idx)}
                hitSlop={8}
                accessibilityLabel="remove-image"
              >
                <Text style={styles.thumbRemoveText}>×</Text>
              </Pressable>
            </View>
          ))}
        </ScrollView>
      ) : null}

      <View style={styles.bar}>
        <Pressable
          accessibilityLabel="attach-image"
          style={styles.iconBtn}
          onPress={addFromLibrary}
          disabled={disabled || atLimit}
        >
          <Text style={[styles.icon, disabled || atLimit ? styles.iconDisabled : null]}>🖼️</Text>
        </Pressable>
        <Pressable
          accessibilityLabel="capture-image"
          style={styles.iconBtn}
          onPress={addFromCamera}
          disabled={disabled || atLimit}
        >
          <Text style={[styles.icon, disabled || atLimit ? styles.iconDisabled : null]}>📷</Text>
        </Pressable>

        <TextInput
          style={styles.input}
          value={text}
          onChangeText={setText}
          placeholder={images.length > 0 ? 'Thêm mô tả (tuỳ chọn)...' : 'Nhập tin nhắn...'}
          placeholderTextColor="#9AA0A6"
          editable={!disabled}
          multiline
          onSubmitEditing={submit}
          blurOnSubmit={false}
        />

        <Pressable
          accessibilityLabel="send"
          style={[styles.send, !canSend ? styles.sendDisabled : null]}
          onPress={submit}
          disabled={!canSend}
        >
          {picking ? <ActivityIndicator color="#FFFFFF" size="small" /> : <Text style={styles.sendText}>➤</Text>}
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { borderTopWidth: 1, borderTopColor: '#ECECEC', backgroundColor: '#FFFFFF' },
  thumbs: { maxHeight: 84 },
  thumbsContent: { paddingHorizontal: 8, paddingTop: 8, gap: 8 },
  thumbBox: { width: 64, height: 64, borderRadius: 10, marginRight: 8 },
  thumb: { width: 64, height: 64, borderRadius: 10, backgroundColor: '#F1F2F6' },
  thumbRemove: {
    position: 'absolute',
    top: -6,
    right: -6,
    width: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: '#D7263D',
    alignItems: 'center',
    justifyContent: 'center',
  },
  thumbRemoveText: { color: '#FFFFFF', fontSize: 14, lineHeight: 16, fontWeight: '700' },
  bar: { flexDirection: 'row', alignItems: 'flex-end', padding: 8 },
  iconBtn: { width: 40, height: 40, alignItems: 'center', justifyContent: 'center' },
  icon: { fontSize: 20 },
  iconDisabled: { opacity: 0.35 },
  input: {
    flex: 1,
    maxHeight: 120,
    minHeight: 40,
    borderRadius: 12,
    backgroundColor: '#F5F6F8',
    paddingHorizontal: 14,
    paddingVertical: 8,
    fontSize: 15,
    color: '#1A1A1A',
  },
  send: {
    marginLeft: 8,
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: '#5840FF',
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendDisabled: { opacity: 0.4 },
  sendText: { color: '#FFFFFF', fontSize: 18 },
});
