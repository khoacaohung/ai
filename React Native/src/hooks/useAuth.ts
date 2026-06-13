/**
 * @explanation ../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (AI CLI auth)
 *
 * In-memory TOTP auth. The session token is NOT persisted, so closing the app
 * forces re-entering the authenticator code each launch (by design).
 */
import { useCallback, useState } from 'react';

import { GATEWAY_BASE_URL } from '../config/gateway';

export interface AuthApi {
  token: string | null;
  user: string | null;
  loading: boolean;
  error: string | null;
  login: (user: string, code: string) => Promise<boolean>;
  logout: () => void;
}

export function useAuth(): AuthApi {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const login = useCallback(async (u: string, code: string): Promise<boolean> => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${GATEWAY_BASE_URL}/api/v2/ai-cli/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user: u.trim(), code: code.trim() }),
      });
      const data = (await res.json().catch(() => ({}))) as { token?: string; user?: string };
      if (!res.ok || !data.token) {
        setError(res.status === 429 ? 'Quá nhiều lần thử, đợi chút rồi thử lại.' : 'Đăng nhập thất bại — kiểm tra tên và mã.');
        setLoading(false);
        return false;
      }
      setToken(data.token);
      setUser(data.user ?? u.trim());
      setLoading(false);
      return true;
    } catch {
      setError('Không kết nối được gateway.');
      setLoading(false);
      return false;
    }
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    setError(null);
  }, []);

  return { token, user, loading, error, login, logout };
}
