import { router, useFocusEffect } from 'expo-router';
import { useCallback } from 'react';
import { Pressable, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Icon } from '@/components/ui';
import { haptic } from '@/lib/feedback';
import { useNotifications } from '@/lib/notifications';
import { useAppTheme } from '@/lib/theme';

/** A bell that shows the unread count and opens the notifications inbox. The count is shared with the
 *  foreground notification watcher (so it stays live); we also refresh whenever the screen regains focus. */
export function NotificationBell({ light }: { light?: boolean }) {
  const t = useAppTheme();
  const { unread, refresh } = useNotifications();

  useFocusEffect(useCallback(() => { refresh(); }, [refresh]));

  // `light` is used in headers that sit on the plain page ground (the Hero has no colored band), so a
  // white-on-translucent-white bell was nearly invisible. Mirror UserAvatar's `light`: a solid primary-filled
  // button with a white icon — legible on the page ground and consistent with the avatar beside it.
  const fg = light ? t.colors.onPrimary : t.colors.onSurface;
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={`Notifications${unread ? `, ${unread} unread` : ''}`}
      hitSlop={8} onPress={() => { haptic.tap(); router.push('/notifications'); }}
      android_ripple={{ color: t.colors.surfaceVariant, borderless: true, radius: 24 }}
      style={{ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center',
        backgroundColor: light ? t.colors.primary : t.colors.elevation.level1 }}>
      <Icon name="bell-outline" size={24} color={fg} />
      {unread > 0 ? (
        <View style={{ position: 'absolute', top: 6, right: 6, minWidth: 20, height: 20, borderRadius: 10, paddingHorizontal: 5,
          backgroundColor: t.colors.error, alignItems: 'center', justifyContent: 'center',
          borderWidth: 2, borderColor: light ? t.colors.primary : t.colors.background }}>
          <Text style={{ color: t.colors.onError, fontSize: 11, fontWeight: '800', lineHeight: 14 }}>
            {unread > 9 ? '9+' : unread}
          </Text>
        </View>
      ) : null}
    </Pressable>
  );
}
