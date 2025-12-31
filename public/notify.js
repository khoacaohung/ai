// public/notify.js — Firebase Cloud Messaging + Browser Notifications
(function () {
  const LOG = (...a) => console.log("[notify.js]", ...a);

  // === CHAINLIT THEME SYNC ===============================================
  // Đồng bộ với theme selection của Chainlit (không force dark mode)
  // Chainlit tự động set data-theme attribute, CSS sẽ tự apply

  function logThemeStatus() {
    const theme = document.body.getAttribute('data-theme');
    LOG(`🎨 Current theme: ${theme || 'not set'} `);

    // Verify dark mode CSS is working
    if (theme === 'dark') {
      LOG('✅ Dark mode is active - tables/modals should be dark');
    } else {
      LOG('💡 Light mode is active - tables/modals should be light');
    }
  }

  // Log theme on page load
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', logThemeStatus);
  } else {
    logThemeStatus();
  }

  // Watch for theme changes (when user switches in Chainlit settings)
  const themeObserver = new MutationObserver((mutations) => {
    mutations.forEach((mutation) => {
      if (mutation.type === 'attributes' && mutation.attributeName === 'data-theme') {
        logThemeStatus();
      }
    });
  });

  // Start observing body for theme changes
  if (document.body) {
    themeObserver.observe(document.body, { attributes: true });
    LOG('👀 Watching for Chainlit theme changes...');
  }
  // ======================================================================

  // === 0) Firebase Cloud Messaging Setup ===============================
  let fcmToken = null;
  let messaging = null;

  // Helper: Register FCM token with backend
  async function registerFcmToken(email) {
    if (!fcmToken || !email) {
      LOG('⚠️ [FCM] Cannot register: token or email missing');
      return false;
    }

    try {
      const currentHost = window.location.hostname;
      const apiUrl = `http://${currentHost}:9001/api/register-fcm-token`;

      LOG('🔧 [FCM] Registering token for:', email);
      const response = await fetch(apiUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fcm_token: fcmToken,
          user_email: email,
          device_info: navigator.userAgent
        })
      });

      if (response.ok) {
        const result = await response.json();
        LOG('✅ [FCM] Token registered:', result);
        localStorage.setItem('fcm_user_email', email);
        return true;
      } else {
        const errorText = await response.text();
        LOG('⚠️ [FCM] Failed to register:', errorText);
        return false;
      }
    } catch (error) {
      LOG('❌ [FCM] Error registering:', error.message);
      return false;
    }
  }

  // Helper: Get user email from various sources
  function getUserEmail() {
    // Priority 1: window object (injected by Chainlit script tag)
    if (window.__chainlit_user_email) {
      return window.__chainlit_user_email;
    }
    // Priority 2: localStorage (also set by Chainlit script)
    const stored = localStorage.getItem('user_email');
    if (stored && stored.includes('@')) {
      return stored;
    }
    return null;
  }

  async function initFirebase() {
    LOG('🚀 [FCM] Starting Firebase initialization...');

    try {
      // Step 1: Register Service Worker
      LOG('🔧 [FCM] Step 1: Registering Service Worker...');
      if ('serviceWorker' in navigator) {
        try {
          const registration = await navigator.serviceWorker.register('/public/firebase-messaging-sw.js');
          LOG('✅ [FCM] Service Worker registered:', registration.scope);
        } catch (swError) {
          LOG('⚠️ [FCM] Service Worker failed:', swError.message);
        }
      }

      // Step 2: Load Firebase SDK
      LOG('🔧 [FCM] Step 2: Loading Firebase SDK...');
      if (!window.firebase) {
        await import('https://www.gstatic.com/firebasejs/10.7.1/firebase-app-compat.js');
        await import('https://www.gstatic.com/firebasejs/10.7.1/firebase-messaging-compat.js');
        LOG('✅ [FCM] Firebase SDK loaded');
      }

      // Step 3: Initialize Firebase
      LOG('🔧 [FCM] Step 3: Initializing Firebase app...');
      const firebaseConfig = {
        apiKey: "AIzaSyARg7fu-yQ2wd5p8LVUp40hvTpa17KJIQ0",
        authDomain: "ai-agent-e4e73.firebaseapp.com",
        projectId: "ai-agent-e4e73",
        storageBucket: "ai-agent-e4e73.firebasestorage.app",
        messagingSenderId: "813633792094",
        appId: "1:813633792094:web:05c355ec8305f27a09accf"
      };

      if (!firebase.apps.length) {
        firebase.initializeApp(firebaseConfig);
      }
      messaging = firebase.messaging();
      LOG('✅ [FCM] Firebase app initialized');

      // Step 4: Request notification permission
      LOG('🔧 [FCM] Step 4: Requesting permission...');
      const permission = await Notification.requestPermission();
      LOG('🔧 [FCM] Permission result:', permission);

      if (permission !== 'granted') {
        LOG('⚠️ [FCM] Permission denied');
        return;
      }

      // Step 5: Get FCM token
      LOG('🔧 [FCM] Step 5: Getting FCM token...');
      fcmToken = await messaging.getToken({
        vapidKey: 'BK8Qq18QTByMBbOXIel-5s6jX7fwooJotMuTBKEeqoRo-xwDeMptzXQfI-n9Sy54v0QvKS4EkGB3xO0pur3IUF4'
      });
      LOG('✅ [FCM] Got token:', fcmToken ? fcmToken.substring(0, 30) + '...' : 'NULL');

      if (!fcmToken) {
        LOG('❌ [FCM] No token received');
        return;
      }

      // Step 6: Find user email and register
      LOG('🔧 [FCM] Step 6: Finding user email...');
      let email = getUserEmail();

      if (email) {
        LOG('✅ [FCM] Found email:', email);
        await registerFcmToken(email);
      } else {
        LOG('⚠️ [FCM] Email not found, will watch for it...');
      }

      // Step 7: Watch for email changes (Chainlit may inject later)
      setInterval(async () => {
        const currentEmail = getUserEmail();
        const lastEmail = localStorage.getItem('fcm_user_email');

        if (currentEmail && currentEmail !== lastEmail && fcmToken) {
          LOG('📧 [FCM] Email detected/changed:', currentEmail);
          await registerFcmToken(currentEmail);
        }
      }, 2000); // Check every 2 seconds

      // Step 8: Handle foreground messages
      messaging.onMessage((payload) => {
        LOG('📩 [FCM] Foreground message:', payload);
        const title = payload.notification?.title || '⏰ Nhắc việc';
        const body = payload.notification?.body || '';
        notify(title, body);
      });

      LOG('✅ [FCM] Firebase initialization complete!');

    } catch (error) {
      LOG('❌ [FCM] Error:', error.message);
      LOG('❌ [FCM] Stack:', error.stack);
    }
  }

  // === 1) Quyền Notification =============================================
  async function ensurePermission() {
    try {
      if (!("Notification" in window)) return "no-support";
      if (Notification.permission === "granted") return "granted";
      return await Notification.requestPermission();
    } catch (e) {
      LOG("permission error:", e);
      return "error";
    }
  }

  // === 2) Beep âm thanh ==================================================
  function beep() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;

      for (let i = 0; i < 3; i++) {
        setTimeout(() => {
          const ctx = new AC();
          const osc = ctx.createOscillator();
          const g = ctx.createGain();
          osc.type = "sine";
          osc.frequency.value = 880;
          g.gain.value = 0.2;
          osc.connect(g);
          g.connect(ctx.destination);
          osc.start();
          setTimeout(() => {
            osc.stop();
            ctx.close();
          }, 500);
        }, i * 700);
      }
    } catch { }
  }

  // === 3) System notification + in-page toast ============================
  async function notify(title, body) {
    let usedSystem = false;
    try {
      if ("Notification" in window) {
        if (Notification.permission !== "granted") {
          const r = await Notification.requestPermission();
          if (r === "granted") {
            new Notification(title, {
              body,
              icon: "/public/logo_ai.png",
              requireInteraction: true,
            });
            usedSystem = true;
          }
        } else {
          new Notification(title, {
            body,
            icon: "/public/logo_ai.png",
            requireInteraction: true,
          });
          usedSystem = true;
        }
      }
    } catch (e) {
      LOG("System notification error:", e);
    }

    // In-page toast fallback
    if (!usedSystem) {
      const toast = document.createElement("div");
      toast.textContent = `${title}: ${body}`;
      Object.assign(toast.style, {
        position: "fixed",
        top: "10px",
        right: "10px",
        background: "#333",
        color: "#fff",
        padding: "10px 16px",
        borderRadius: "8px",
        zIndex: 99999,
        maxWidth: "300px",
        boxShadow: "0 4px 12px rgba(0,0,0,.3)",
      });
      document.body.appendChild(toast);
      setTimeout(() => toast.remove(), 5000);
    }

    beep();
  }

  // === 4) Nhận dạng text reminder ========================================
  function isReminderText(t) {
    if (!t || typeof t !== "string") return false;
    const kw = ["⏰ ĐÃ ĐẾN GIỜ", "NHẮC VIỆC", "REMINDER", "⏰ NHẮC VIỆC"];
    const up = t.toUpperCase();
    return kw.some((k) => up.includes(k));
  }

  function extractTextFromNode(node) {
    if (!node) return "";
    if (node.nodeType === Node.TEXT_NODE) {
      return node.textContent || "";
    }
    const textContent = node.textContent || node.innerText || "";
    return textContent.trim();
  }

  // === 5) Debounce + fire ================================================
  const lastToast = { hash: "", ts: 0 };
  function fireIfReminder(textBlock) {
    if (!isReminderText(textBlock)) return;

    const now = Date.now();
    const hash = textBlock.trim().slice(0, 80);
    if (hash === lastToast.hash && now - lastToast.ts < 10000) return;
    lastToast.hash = hash;
    lastToast.ts = now;

    const title = "⏰ Nhắc việc";
    const body = textBlock.slice(0, 200);
    LOG("Detected reminder →", body);
    notify(title, body);
  }

  // === 6) Observer + scan ================================================
  function scanExisting() {
    const messageContainer =
      document.querySelector('[data-cy="messages-container"]') ||
      document.querySelector('.step') ||
      document.querySelector('#messages') ||
      document.querySelector('main');

    if (!messageContainer) {
      LOG("⚠️ Message container not found yet");
      return;
    }

    const nodes = messageContainer.querySelectorAll('*');
    let found = 0;
    nodes.forEach((n) => {
      const t = extractTextFromNode(n);
      if (isReminderText(t)) {
        found++;
        fireIfReminder(t);
      }
    });
    LOG("Initial scan, found =", found);
  }

  function setupObserver() {
    const root =
      document.querySelector('[data-cy="messages-container"]') ||
      document.querySelector('.step') ||
      document.querySelector('#messages') ||
      document.querySelector('main');

    if (!root) {
      LOG("⚠️ Message container not found, retrying in 1s...");
      setTimeout(setupObserver, 1000);
      return;
    }

    LOG("Observer root element:", root.tagName, root.className || root.id);

    const seen = new WeakSet();
    const ob = new MutationObserver((muts) => {
      muts.forEach((m) => {
        m.addedNodes.forEach((node) => {
          if (!(node instanceof HTMLElement)) return;
          if (seen.has(node)) return;
          seen.add(node);

          const t = extractTextFromNode(node);
          if (t && t.length > 10) {
            fireIfReminder(t);
          }
        });
      });
    });
    ob.observe(root, { childList: true, subtree: true });
    LOG("observer started");
  }

  // === 7) Boot ===========================================================
  function initNotifications() {
    LOG("Initializing notifications...");
    scanExisting();
    setupObserver();
    LOG("ready");
  }

  // Đợi DOM loaded và Chainlit app ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', async () => {
      LOG("DOM loaded, waiting 3s for Chainlit...");
      setTimeout(async () => {
        LOG("permission:", await ensurePermission());
        await initFirebase();
        initNotifications();
      }, 3000);
    });
  } else {
    LOG("DOM already loaded, waiting 3s for Chainlit...");
    setTimeout(async () => {
      LOG("permission:", await ensurePermission());
      await initFirebase();
      initNotifications();
    }, 3000);
  }
})();
