import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';
import { WebReaderScreen } from './src/screens/WebReaderScreen';
import { ChatScreen } from './src/screens/ChatScreen';
import { LoginScreen } from './src/screens/LoginScreen';
import { useAuth } from './src/hooks/useAuth';

type Tab = 'web' | 'chat';

export default function App() {
  return (
    <SafeAreaProvider>
      <AppInner />
    </SafeAreaProvider>
  );
}

function AppInner() {
  const auth = useAuth();
  const insets = useSafeAreaInsets();
  const [tab, setTab] = useState<Tab>('chat');

  if (!auth.token) {
    return (
      <View style={styles.root}>
        <StatusBar style="light" />
        <LoginScreen auth={auth} />
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <StatusBar style="dark" />
      <View style={styles.body}>
        {tab === 'web' ? (
          <WebReaderScreen />
        ) : (
          <ChatScreen token={auth.token} user={auth.user ?? ''} onLogout={auth.logout} />
        )}
      </View>
      <View style={[styles.tabbar, { paddingBottom: Math.max(insets.bottom, 12) }]}>
        <Pressable style={styles.tab} onPress={() => setTab('web')}>
          <Text style={[styles.tabText, tab === 'web' ? styles.tabActive : null]}>🌐 Web</Text>
        </Pressable>
        <Pressable style={styles.tab} onPress={() => setTab('chat')}>
          <Text style={[styles.tabText, tab === 'chat' ? styles.tabActive : null]}>🤖 AI Chat</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#000000' },
  body: { flex: 1 },
  tabbar: { flexDirection: 'row', backgroundColor: '#101114', borderTopWidth: 1, borderTopColor: '#23252B' },
  tab: { flex: 1, alignItems: 'center', paddingVertical: 10 },
  tabText: { color: '#9AA0A6', fontSize: 13, fontWeight: '600' },
  tabActive: { color: '#FFFFFF' },
});
