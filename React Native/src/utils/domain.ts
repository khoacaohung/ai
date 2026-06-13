export function getHostName(url: string): string {
  try {
    return new URL(url).hostname.toLowerCase();
  } catch {
    return '';
  }
}

export function isAllowedHost(url: string, allowedHosts: string[]): boolean {
  const host = getHostName(url);
  if (!host) {
    return false;
  }

  return allowedHosts.some((allowedHost) => {
    const normalized = allowedHost.toLowerCase();
    return host === normalized || host.endsWith(`.${normalized}`);
  });
}
