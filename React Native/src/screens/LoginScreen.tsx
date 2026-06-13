/**
 * @explanation ../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI login)
 *
 * TOTP login: enter username + the 6-digit code from the authenticator app.
 */
import React, { useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { GATEWAY_USER } from '../config/gateway';
import { AuthApi } from '../hooks/useAuth';

export function LoginScreen({ auth }: { auth: AuthApi }): React.ReactElement {
  const [user, setUser] = useState(GATEWAY_USER);
  const [code, setCode] = useState('');

  const canSubmit = user.trim().length > 0 && code.trim().length === 6 && !auth.loading;
  const submit = (): void => {
    if (canSubmit) auth.login(user, code);
  };

  return (
    <KeyboardAvoidingView style={styles.root} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.card}>
        <Text style={styles.title}>🔐 Đăng nhập</Text>
        <Text style={styles.subtitle}>Nhập mã 6 số từ app Authenticator</Text>

        <Text style={styles.label}>Email</Text>
        <TextInput
          style={styles.input}
          value={user}
          onChangeText={setUser}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="email-address"
          placeholder="email@oshima.vn"
          placeholderTextColor="#9AA0A6"
        />

        <Text style={styles.label}>Mã xác thực (6 số)</Text>
        <TextInput
          style={[styles.input, styles.code]}
          value={code}
          onChangeText={(t) => setCode(t.replace(/[^0-9]/g, '').slice(0, 6))}
          keyboardType="number-pad"
          maxLength={6}
          placeholder="000000"
          placeholderTextColor="#9AA0A6"
          onSubmitEditing={submit}
        />

        {auth.error ? <Text style={styles.error}>⚠️ {auth.error}</Text> : null}

        <Pressable style={[styles.button, !canSubmit ? styles.buttonDisabled : null]} onPress={submit} disabled={!canSubmit}>
          {auth.loading ? <ActivityIndicator color="#FFFFFF" /> : <Text style={styles.buttonText}>Đăng nhập</Text>}
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#0E0F12', alignItems: 'center', justifyContent: 'center', padding: 24 },
  card: { width: '100%', maxWidth: 420, backgroundColor: '#FFFFFF', borderRadius: 16, padding: 24 },
  title: { fontSize: 22, fontWeight: '700', color: '#0A0A0A' },
  subtitle: { fontSize: 13, color: '#747474', marginTop: 4, marginBottom: 16 },
  label: { fontSize: 13, color: '#404040', marginTop: 12, marginBottom: 6 },
  input: { borderWidth: 1, borderColor: '#E3E5EA', borderRadius: 10, paddingHorizontal: 14, paddingVertical: 10, fontSize: 16, color: '#1A1A1A' },
  code: { letterSpacing: 8, fontSize: 22, textAlign: 'center' },
  error: { color: '#D7263D', marginTop: 12, fontSize: 13 },
  button: { marginTop: 20, backgroundColor: '#5840FF', borderRadius: 12, paddingVertical: 14, alignItems: 'center' },
  buttonDisabled: { opacity: 0.4 },
  buttonText: { color: '#FFFFFF', fontSize: 16, fontWeight: '600' },
});
