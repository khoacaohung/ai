export const APP_NAME = 'AI New Mobile';
export const DEFAULT_HOME_URL = 'https://agentsv2.oshima.vn/';
export const URL_PLACEHOLDER = 'Nhap URL hoac domain';
export const APP_SCHEME = 'ainewmobile';

export const STRICT_DOMAIN_WHITELIST = false;
export const ALLOWED_HOSTS = ['agentsv2.oshima.vn', 'oshima.vn'];
export const PULL_TO_REFRESH_ENABLED = true;
export const WEBVIEW_USER_AGENT_SUFFIX = `${APP_NAME}/1.0 WebReader`;

export const EXTERNAL_SCHEMES = [
  'mailto:',
  'tel:',
  'sms:',
  'intent:',
  'market:',
  'maps:',
];

export const INJECTED_WEBVIEW_BEFORE_CONTENT_SCRIPT = `
  (function() {
    function ensureViewport() {
      var meta = document.querySelector('meta[name="viewport"]');
      if (!meta) {
        meta = document.createElement('meta');
        meta.name = 'viewport';
        document.head.appendChild(meta);
      }
      meta.content = 'width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover';
    }

    function injectReaderCss() {
      var style = document.getElementById('rn-reader-style');
      if (style) return;
      style = document.createElement('style');
      style.id = 'rn-reader-style';
      style.innerHTML = [
        'html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }',
        'body { overscroll-behavior-y: contain; }',
        'img, video, iframe, table { max-width: 100% !important; height: auto !important; }',
        '[style*="position:fixed"], [style*="position: sticky"] { max-width: 100vw; }',
        'input, textarea, select, button { font: inherit; }'
      ].join('');
      document.head.appendChild(style);
    }

    ensureViewport();
    injectReaderCss();
    true;
  })();
`;

export const INJECTED_WEBVIEW_SCRIPT = `
  (function() {
    function notify() {
      if (!window.ReactNativeWebView) return;
      window.ReactNativeWebView.postMessage(JSON.stringify({
        type: 'pageMeta',
        title: document.title || '',
        url: window.location.href || ''
      }));
    }

    notify();
    window.addEventListener('load', notify);
    window.addEventListener('hashchange', notify);
    window.addEventListener('popstate', notify);
    document.addEventListener('visibilitychange', function() {
      if (document.visibilityState === 'hidden') {
        var media = document.querySelectorAll('video, audio');
        media.forEach(function(node) {
          if (node && typeof node.pause === 'function') node.pause();
        });
      }
    });
    true;
  })();
`;
