/**
 * @explanation ../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI chat client config)
 *
 * Gateway connection config. Values come from Expo public env vars at build
 * time; defaults target the DEV gateway on loopback. The bearer token maps to a
 * user on the gateway side (per-user token); never hardcode a real token here.
 */
export const GATEWAY_BASE_URL: string =
  process.env.EXPO_PUBLIC_AI_CLI_GATEWAY_URL ?? 'http://127.0.0.1:9030';

export const GATEWAY_TOKEN: string = process.env.EXPO_PUBLIC_AI_CLI_TOKEN ?? '';

/** Identity sent up with every turn; the gateway requires it to match the token. */
/** Optional prefill for the login email; empty means the user types their email. */
export const GATEWAY_USER: string = process.env.EXPO_PUBLIC_AI_CLI_USER ?? '';

export type CliKind = 'claude' | 'codex';

export const DEFAULT_CLI: CliKind = 'claude';

/** Phase 1 supports Claude only; codex is shown but disabled in the UI. */
export const SUPPORTED_CLIS: CliKind[] = ['claude'];
