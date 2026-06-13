/**
 * @explanation ../../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat UI)
 */
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { CliKind, SUPPORTED_CLIS } from '../../config/gateway';

export interface CliSelectorProps {
  value: CliKind;
  onChange: (cli: CliKind) => void;
}

const OPTIONS: CliKind[] = ['claude', 'codex'];

export function CliSelector({ value, onChange }: CliSelectorProps): React.ReactElement {
  return (
    <View style={styles.row}>
      {OPTIONS.map((option) => {
        const supported = SUPPORTED_CLIS.includes(option);
        const active = value === option;
        return (
          <Pressable
            key={option}
            disabled={!supported}
            onPress={() => supported && onChange(option)}
            style={[styles.chip, active ? styles.chipActive : null, !supported ? styles.chipDisabled : null]}
          >
            <Text style={[styles.label, active ? styles.labelActive : null]}>
              {option === 'claude' ? 'Claude' : 'Codex'}
              {!supported ? ' (sắp có)' : ''}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: 8, paddingHorizontal: 12, paddingVertical: 8, backgroundColor: '#FFFFFF' },
  chip: { paddingHorizontal: 14, paddingVertical: 6, borderRadius: 16, backgroundColor: '#F1F2F6' },
  chipActive: { backgroundColor: '#5840FF' },
  chipDisabled: { opacity: 0.4 },
  label: { fontSize: 13, color: '#4A4A4A' },
  labelActive: { color: '#FFFFFF', fontWeight: '600' },
});
