import { memo } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

type BrowserHeaderProps = {
  title: string;
  onGoBack: () => void;
  onReload: () => void;
  onGoHome: () => void;
  canGoBack: boolean;
  isLoading: boolean;
};

type ControlButtonProps = {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  active?: boolean;
};

const ControlButton = memo(function ControlButton({
  label,
  onPress,
  disabled,
  active,
}: ControlButtonProps) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={[
        styles.iconButton,
        active && styles.iconButtonActive,
        disabled && styles.iconButtonDisabled,
      ]}
    >
      <Text style={styles.iconButtonText}>{label}</Text>
    </Pressable>
  );
});

export const BrowserHeader = memo(function BrowserHeader({
  title,
  onGoBack,
  onReload,
  onGoHome,
  canGoBack,
  isLoading,
}: BrowserHeaderProps) {
  return (
    <View style={styles.wrapper}>
      <View style={styles.titleRow}>
        <View style={styles.titleBlock}>
          <Text numberOfLines={1} style={styles.title}>
            {title}
          </Text>
          <Text numberOfLines={1} style={styles.subtitle}>
            agentsv2.oshima.vn
          </Text>
        </View>
        <View style={styles.controls}>
          <ControlButton disabled={!canGoBack} label="Back" onPress={onGoBack} />
          <ControlButton active={isLoading} label="Reload" onPress={onReload} />
          <ControlButton label="Home" onPress={onGoHome} />
        </View>
      </View>
    </View>
  );
});

const styles = StyleSheet.create({
  wrapper: {
    backgroundColor: '#0f1728',
    borderBottomWidth: 1,
    borderBottomColor: '#1d2842',
    paddingHorizontal: 14,
    paddingTop: 14,
    paddingBottom: 12,
  },
  titleRow: {
    alignItems: 'center',
    flexDirection: 'row',
    gap: 12,
  },
  titleBlock: {
    flex: 1,
  },
  title: {
    color: '#f8fbff',
    fontSize: 20,
    fontWeight: '700',
  },
  subtitle: {
    color: '#8ea1c8',
    fontSize: 12,
    marginTop: 2,
  },
  controls: {
    flexDirection: 'row',
    gap: 8,
  },
  iconButton: {
    alignItems: 'center',
    backgroundColor: '#16223a',
    borderRadius: 10,
    justifyContent: 'center',
    minWidth: 64,
    paddingHorizontal: 12,
    paddingVertical: 9,
  },
  iconButtonActive: {
    backgroundColor: '#21345d',
  },
  iconButtonDisabled: {
    opacity: 0.38,
  },
  iconButtonText: {
    color: '#f8fbff',
    fontSize: 13,
    fontWeight: '700',
  },
});
