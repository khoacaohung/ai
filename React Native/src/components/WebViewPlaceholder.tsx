import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

type WebViewPlaceholderProps = {
  title: string;
  subtitle: string;
  loading?: boolean;
};

export function WebViewPlaceholder({
  title,
  subtitle,
  loading,
}: WebViewPlaceholderProps) {
  return (
    <View style={styles.container}>
      {loading ? <ActivityIndicator color="#8fb4ff" size="large" /> : null}
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.subtitle}>{subtitle}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    backgroundColor: '#0b1220',
    flex: 1,
    gap: 12,
    justifyContent: 'center',
    paddingHorizontal: 24,
  },
  title: {
    color: '#f8fbff',
    fontSize: 20,
    fontWeight: '800',
    textAlign: 'center',
  },
  subtitle: {
    color: '#b8c4db',
    fontSize: 15,
    lineHeight: 22,
    textAlign: 'center',
  },
});
