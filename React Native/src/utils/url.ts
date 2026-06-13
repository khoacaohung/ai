export function normalizeUrl(rawValue: string): string {
  const value = rawValue.trim();
  if (!value) {
    return '';
  }

  if (/^[a-zA-Z][a-zA-Z\d+\-.]*:/.test(value)) {
    return value;
  }

  return `https://${value}`;
}

export function isHttpUrl(value: string): boolean {
  return /^https?:\/\//i.test(value);
}

export function getDisplayUrl(value: string): string {
  return value.replace(/^https?:\/\//i, '');
}
