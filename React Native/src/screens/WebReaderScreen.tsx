import { useEffect, useState } from 'react';
import {
  BackHandler,
  Linking,
  StyleSheet,
  View,
} from 'react-native';
import {
  WebView,
  WebViewMessageEvent,
  WebViewNavigation,
} from 'react-native-webview';
import type {
  ShouldStartLoadRequest,
  WebViewProgressEvent,
} from 'react-native-webview/lib/WebViewTypes';

import { WebViewPlaceholder } from '../components/WebViewPlaceholder';
import {
  EXTERNAL_SCHEMES,
  INJECTED_WEBVIEW_BEFORE_CONTENT_SCRIPT,
  INJECTED_WEBVIEW_SCRIPT,
  PULL_TO_REFRESH_ENABLED,
  STRICT_DOMAIN_WHITELIST,
  WEBVIEW_USER_AGENT_SUFFIX,
  ALLOWED_HOSTS,
} from '../config/webview';
import { useWebViewController } from '../hooks/useWebViewController';
import { isAllowedHost } from '../utils/domain';
import { isHttpUrl, normalizeUrl } from '../utils/url';

type PageMetaMessage = {
  type: 'pageMeta';
  title?: string;
  url?: string;
};

export function WebReaderScreen() {
  const {
    webViewRef,
    currentUrl,
    setCurrentUrl,
    setInputUrl,
    setPageTitle,
    canGoBack,
    setCanGoBack,
    setProgress,
    setIsLoading,
  } = useWebViewController();

  const [lastError, setLastError] = useState<string | null>(null);

  useEffect(() => {
    const subscription = BackHandler.addEventListener(
      'hardwareBackPress',
      () => {
        if (canGoBack) {
          webViewRef.current?.goBack();
          return true;
        }

        return false;
      },
    );

    return () => subscription.remove();
  }, [canGoBack, webViewRef]);

  const handleExternalOpen = async (url: string) => {
    try {
      await Linking.openURL(url);
    } catch {
      setLastError(`Khong mo duoc lien ket ngoai: ${url}`);
    }
  };

  const handleShouldStartLoad = (request: ShouldStartLoadRequest) => {
    const nextUrl = normalizeUrl(request.url);

    if (isHttpUrl(nextUrl)) {
      if (STRICT_DOMAIN_WHITELIST && !isAllowedHost(nextUrl, ALLOWED_HOSTS)) {
        setLastError(`Domain bi chan boi whitelist: ${nextUrl}`);
        return false;
      }
      return true;
    }

    const isExternalScheme = EXTERNAL_SCHEMES.some((scheme) =>
      nextUrl.startsWith(scheme),
    );

    if (isExternalScheme) {
      void handleExternalOpen(nextUrl);
    } else {
      setLastError(`Scheme khong duoc ho tro trong WebView: ${nextUrl}`);
    }

    return false;
  };

  const handleNavigationChange = (state: WebViewNavigation) => {
    setCanGoBack(state.canGoBack);
    setCurrentState(state.url);
    setPageTitle(state.title || 'Web Reader');
    setLastError(null);
  };

  const setCurrentState = (url: string) => {
    const normalized = normalizeUrl(url);
    setInputUrl(normalized);
    if (normalized !== currentUrl) {
      setCurrentUrl(normalized);
    }
  };

  const handleMessage = (event: WebViewMessageEvent) => {
    try {
      const payload = JSON.parse(event.nativeEvent.data) as PageMetaMessage;
      if (payload.type === 'pageMeta') {
        if (payload.title) {
          setPageTitle(payload.title);
        }
        if (payload.url) {
          setInputUrl(payload.url);
        }
      }
    } catch {
      // Ignore malformed bridge messages from the page.
    }
  };

  return (
    <View style={styles.screen}>
      <View style={styles.webviewContainer}>
        <WebView
          allowsBackForwardNavigationGestures
          allowsFullscreenVideo
          allowsInlineMediaPlayback
          applicationNameForUserAgent={WEBVIEW_USER_AGENT_SUFFIX}
          androidLayerType="hardware"
          cacheEnabled
          cacheMode="LOAD_DEFAULT"
          domStorageEnabled
          geolocationEnabled={false}
          injectedJavaScriptBeforeContentLoaded={
            INJECTED_WEBVIEW_BEFORE_CONTENT_SCRIPT
          }
          injectedJavaScriptBeforeContentLoadedForMainFrameOnly
          injectedJavaScript={INJECTED_WEBVIEW_SCRIPT}
          javaScriptEnabled
          mediaPlaybackRequiresUserAction={false}
          mixedContentMode="compatibility"
          onError={(event) =>
            setLastError(event.nativeEvent.description || 'Tai trang that bai')
          }
          onHttpError={(event) =>
            setLastError(`HTTP ${event.nativeEvent.statusCode}`)
          }
          onLoadEnd={() => {
            setIsLoading(false);
            setProgress(1);
          }}
          onLoadProgress={(event: WebViewProgressEvent) => {
            setIsLoading(event.nativeEvent.progress < 1);
            setProgress(event.nativeEvent.progress);
          }}
          onLoadStart={() => {
            setIsLoading(true);
            setProgress(0.08);
          }}
          onMessage={handleMessage}
          onNavigationStateChange={handleNavigationChange}
          onOpenWindow={(event) => {
            const targetUrl = normalizeUrl(event.nativeEvent.targetUrl);
            if (isHttpUrl(targetUrl)) {
              if (
                STRICT_DOMAIN_WHITELIST &&
                !isAllowedHost(targetUrl, ALLOWED_HOSTS)
              ) {
                setLastError(`Popup bi chan boi whitelist: ${targetUrl}`);
                return;
              }
              setCurrentUrl(targetUrl);
              setInputUrl(targetUrl);
              return;
            }
            void handleExternalOpen(targetUrl);
          }}
          onShouldStartLoadWithRequest={handleShouldStartLoad}
          originWhitelist={['http://*', 'https://*']}
          pullToRefreshEnabled={PULL_TO_REFRESH_ENABLED}
          renderError={() => (
            <WebViewPlaceholder
              subtitle={lastError || 'Khong tai duoc noi dung trang web.'}
              title="Khong the tai trang"
            />
          )}
          renderLoading={() => (
            <WebViewPlaceholder
              loading
              subtitle="Dang tai va toi uu giao dien cho man hinh di dong."
              title="Dang tai noi dung"
            />
          )}
          setSupportMultipleWindows={false}
          sharedCookiesEnabled
          source={{ uri: currentUrl }}
          startInLoadingState
          style={styles.webview}
          thirdPartyCookiesEnabled
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    backgroundColor: '#0b1220',
    flex: 1,
  },
  webviewContainer: {
    backgroundColor: '#0b1220',
    flex: 1,
  },
  webview: {
    backgroundColor: '#0b1220',
    flex: 1,
  },
});
