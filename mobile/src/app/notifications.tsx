import { type ComponentProps, useEffect } from 'react';
import { View } from 'react-native';
import { Text } from 'react-native-paper';

import { ErrorState, FadeIn, Hero, Icon, LoadingCards, Panel, Screen, StackedContext } from '@/components/ui';
import { api } from '@/lib/api';
import { radius, space, useAppTheme } from '@/lib/theme';
import type { NotificationFeed } from '@/lib/types';
import { useLoad } from '@/lib/useLoad';

function ago(iso: string): string {
  const then = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : iso + 'Z').getTime();
  const s = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (s < 60) return 'just now';
  const m = Math.round(s / 60); if (m < 60) return `${m}m ago`;
  const h = Math.round(m / 60); if (h < 24) return `${h}h ago`;
  const d = Math.round(h / 24); if (d < 7) return `${d}d ago`;
  return new Date(then).toLocaleDateString();
}

type IconName = ComponentProps<typeof Icon>["name"];
const ICON: Record<string, IconName> = { attendance: 'account-check-outline', fees: 'cash', general: 'bell-outline' };

export default function Notifications() {
  const t = useAppTheme();
  const { data, error, reload, refresh, refreshing } = useLoad(() => api<NotificationFeed>('/notifications', { params: { limit: 50 } }));

  // Opening the inbox clears the unread badge.
  useEffect(() => { api('/notifications/read', { method: 'POST', body: {} }).catch(() => {}); }, []);

  return (
    <StackedContext.Provider value={true}>
      <View style={{ flex: 1, backgroundColor: t.colors.background }}>
        <Screen onRefresh={refresh} refreshing={refreshing}
          header={<Hero title="Notifications" subtitle="Attendance alerts & updates" compact />}>
          {error ? <ErrorState message={error} onRetry={reload} /> : null}
          {!data ? <LoadingCards /> : data.items.length === 0 ? (
            <View style={{ alignItems: 'center', paddingVertical: space.xl * 2 }}>
              <Icon name="bell-sleep-outline" size={56} color={t.colors.onSurfaceVariant} />
              <Text variant="titleMedium" style={{ color: t.colors.onSurface, marginTop: space.md }}>No notifications yet</Text>
              <Text variant="bodyMedium" style={{ color: t.colors.onSurfaceVariant, marginTop: 2, textAlign: 'center' }}>
                You'll see attendance alerts and school updates here.
              </Text>
            </View>
          ) : (
            data.items.map((n, i) => (
              <FadeIn key={n.id} index={i}>
                <Panel style={{ marginBottom: space.sm, flexDirection: 'row', gap: space.md, alignItems: 'flex-start',
                  borderColor: n.read ? t.colors.outlineVariant : t.colors.primary, borderWidth: n.read ? 1 : 1.5 }}>
                  <View style={{ width: 44, height: 44, borderRadius: radius.md, alignItems: 'center', justifyContent: 'center',
                    backgroundColor: t.colors.primaryContainer }}>
                    <Icon name={ICON[n.kind] ?? ICON.general} size={22} color={t.colors.primary} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                      <Text variant="titleSmall" style={{ color: t.colors.onSurface, flex: 1 }}>{n.title}</Text>
                      {!n.read ? <View style={{ width: 9, height: 9, borderRadius: 5, backgroundColor: t.colors.primary }} /> : null}
                    </View>
                    <Text variant="bodyMedium" style={{ color: t.colors.onSurfaceVariant, marginTop: 1 }}>{n.body}</Text>
                    <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant, marginTop: 4, opacity: 0.8 }}>{ago(n.created_at)}</Text>
                  </View>
                </Panel>
              </FadeIn>
            ))
          )}
        </Screen>
      </View>
    </StackedContext.Provider>
  );
}
