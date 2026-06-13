import { memo } from 'react';
import { StyleSheet, View } from 'react-native';

type WebProgressBarProps = {
  progress: number;
  visible: boolean;
};

export const WebProgressBar = memo(function WebProgressBar({
  progress,
  visible,
}: WebProgressBarProps) {
  if (!visible) {
    return null;
  }

  return (
    <View style={styles.track}>
      <View style={[styles.fill, { width: `${Math.max(progress * 100, 8)}%` }]} />
    </View>
  );
});

const styles = StyleSheet.create({
  track: {
    backgroundColor: '#111b2f',
    height: 3,
    width: '100%',
  },
  fill: {
    backgroundColor: '#8fb4ff',
    borderRadius: 999,
    height: '100%',
  },
});
