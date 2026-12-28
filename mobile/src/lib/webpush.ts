// Web-only: subscribe the installed PWA to Web Push (VAPID). A no-op on native (phones use expo-notifications) and
// wherever the browser or the server don't support it. iOS only allows this from the Home-Screen-installed app (16.4+).
import { Platform } from 'react-native';

import { api } from './api';

export function pushSupported(): boolean {
  return (
    Platform.OS === 'web' &&
    typeof window !== 'undefined' &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    typeof Notification !== 'undefined'
  );
}

/** True when launched from the Home Screen (standalone), which iOS requires before it will allow push. */
export function isStandalone(): boolean {
  if (Platform.OS !== 'web' || typeof window === 'undefined') return false;
  const nav = navigator as Navigator & { standalone?: boolean };
  return window.matchMedia?.('(display-mode: standalone)').matches || nav.standalone === true;
}

/** iPhone/iPad on the web. On iOS, push only exists in the Home-Screen app, so a Safari tab can't subscribe. */
export function isIOS(): boolean {
  if (Platform.OS !== 'web' || typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  const iPadOS = /Macintosh/.test(ua) && typeof document !== 'undefined' && 'ontouchend' in document; // iPadOS reports as Mac
  return /iPad|iPhone|iPod/.test(ua) || iPadOS;
}

export function permission(): NotificationPermission | 'unsupported' {
  return pushSupported() ? Notification.permission : 'unsupported';
}

export async function isSubscribed(): Promise<boolean> {
  if (!pushSupported()) return false;
  const reg = await navigator.serviceWorker.getRegistration();
  return !!(reg && (await reg.pushManager.getSubscription()));
}

function urlB64ToUint8(base64: string): Uint8Array {
  const pad = '='.repeat((4 - (base64.length % 4)) % 4);
  const b64 = (base64 + pad).replace(/-/g, '+').replace(/_/g, '/');
  const raw = atob(b64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) out[i] = raw.charCodeAt(i);
  return out;
}

export type EnableResult = 'ok' | 'denied' | 'unsupported' | 'unconfigured' | 'error';

/** Ask permission, subscribe through the service worker, and register the subscription with the server. */
export async function enablePush(): Promise<EnableResult> {
  if (!pushSupported()) return 'unsupported';
  try {
    const { key } = await api<{ key: string }>('/push/web/key');
    if (!key) return 'unconfigured';                       // server has no VAPID keys set
    const perm = await Notification.requestPermission();
    if (perm !== 'granted') return 'denied';
    const reg = await navigator.serviceWorker.ready;
    const sub =
      (await reg.pushManager.getSubscription()) ??
      (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlB64ToUint8(key) as BufferSource }));
    const keys = sub.toJSON().keys ?? {};
    await api('/push/web/subscribe', { body: { endpoint: sub.endpoint, keys: { p256dh: keys.p256dh, auth: keys.auth } } });
    return 'ok';
  } catch {
    return 'error';
  }
}
