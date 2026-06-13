import { useDeferredValue, useMemo, useRef, useState } from 'react';
import { WebView } from 'react-native-webview';

import { DEFAULT_HOME_URL } from '../config/webview';
import { normalizeUrl } from '../utils/url';

export function useWebViewController() {
  const webViewRef = useRef<WebView>(null);
  const [currentUrl, setCurrentUrl] = useState(DEFAULT_HOME_URL);
  const [inputUrl, setInputUrl] = useState(DEFAULT_HOME_URL);
  const [pageTitle, setPageTitle] = useState('Web Reader');
  const [canGoBack, setCanGoBack] = useState(false);
  const [canGoForward, setCanGoForward] = useState(false);
  const [progress, setProgress] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const deferredInputUrl = useDeferredValue(inputUrl);

  const normalizedInputUrl = useMemo(
    () => normalizeUrl(deferredInputUrl),
    [deferredInputUrl],
  );

  const commitUrl = (value?: string) => {
    const nextUrl = normalizeUrl(value ?? inputUrl);
    if (!nextUrl) {
      return;
    }

    setCurrentUrl(nextUrl);
    setInputUrl(nextUrl);
  };

  const goHome = () => {
    setCurrentUrl(DEFAULT_HOME_URL);
    setInputUrl(DEFAULT_HOME_URL);
  };

  return {
    webViewRef,
    currentUrl,
    setCurrentUrl,
    inputUrl,
    setInputUrl,
    pageTitle,
    setPageTitle,
    canGoBack,
    setCanGoBack,
    canGoForward,
    setCanGoForward,
    progress,
    setProgress,
    isLoading,
    setIsLoading,
    normalizedInputUrl,
    commitUrl,
    goHome,
  };
}
