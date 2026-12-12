// Foreground notification feedback. The backend stores an in-app notification per recipient and also fires a
// push (FCM). Push only arrives on a primary install with Google Play Services — a cloned/parallel-space app
// can't register an FCM token, so those users would otherwise see nothing but the bell's unread badge creep up
// on their next screen focus. This watcher polls the inbox while the app is foreground and shows a toast the
// moment a genuinely new notification lands, independent of push. The unread count is shared so the bell badge
// stays live too.
import { router } from 'expo-router';
import { createContext, ReactNode, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';

import { api } from './api';
import { useAuth } from './auth';
import { haptic, useToast } from './feedback';
import type { NotificationFeed } from './types';

type NotificationsValue = { unread: number; refresh: () => void };
const NotifCtx = createContext<NotificationsValue>({ unread: 0, refresh: () => {} });

const POLL_MS = 30_000;            // while the app is in the foreground
const FRESH_MS = 5 * 60 * 1000;    // only toast notifications created in the last few minutes

export function NotificationProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const toast = useToast();
  const [unread, setUnread] = useState(0);
  const lastTopId = useRef<number | null>(null);
  const primed = useRef(false);    // skip the first fetch so we don't toast notifications that arrived while away

  const refresh = useCallback(async () => {
    try {
      const f = await api<NotificationFeed>('/notifications', { params: { limit: 5 } });
      setUnread(f.unread);
      const top = f.items[0];
      if (!top) { lastTopId.current = null; return; }
      const firstLoad = !primed.current;
      primed.current = true;
      const isNew = !firstLoad && top.id !== lastTopId.current && !top.read
        && Date.now() - new Date(top.created_at).getTime() < FRESH_MS;
      lastTopId.current = top.id;
      if (isNew) {
        haptic.light();
        toast(top.title ? (top.body ? `${top.title} — ${top.body}` : top.title) : (top.body || 'New notification'),
          { action: { label: 'View', onPress: () => router.push('/notifications') } });
      }
    } catch {
      /* offline or the server is waking up — try again on the next tick */
    }
  }, [toast]);

  useEffect(() => {
    if (!user) { primed.current = false; lastTopId.current = null; setUnread(0); return; }
    refresh();
    const id = setInterval(() => { if (AppState.currentState === 'active') refresh(); }, POLL_MS);
    const sub = AppState.addEventListener('change', (s) => { if (s === 'active') refresh(); });
    return () => { clearInterval(id); sub.remove(); };
  }, [user, refresh]);

  return <NotifCtx.Provider value={{ unread, refresh }}>{children}</NotifCtx.Provider>;
}

export const useNotifications = () => useContext(NotifCtx);
