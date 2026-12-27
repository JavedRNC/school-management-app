import { useState } from 'react';
import { Platform, View } from 'react-native';
import { Button, Text } from 'react-native-paper';

import { Icon, IconBadge, type IconName } from '@/components/ui';
import { api } from '@/lib/api';
import { biometricAvailable, registerDevice } from '@/lib/biometric';
import { useToast } from '@/lib/feedback';
import { cardEdge, radius, shadow as elev, space, useAppTheme } from '@/lib/theme';
import type { MyBiometricDevice } from '@/lib/types';
import { useLoad } from '@/lib/useLoad';

/** F56: when the school uses phone biometrics, a staff member registers this phone here; the principal approves it.
 *  Renders nothing unless the school's source is 'phone'. */
export function BiometricEnrol() {
  const t = useAppTheme();
  const toast = useToast();
  const settings = useLoad(() => api<{ source: string }>('/biometric/settings'));
  const dev = useLoad(() => api<MyBiometricDevice>('/biometric/devices/me'));
  const [busy, setBusy] = useState(false);

  if (settings.data && settings.data.source !== 'phone') return null;
  const status = dev.data?.status ?? 'none';

  async function enroll() {
    setBusy(true);
    try {
      if (!(await biometricAvailable())) {
        toast('Biometric sign-in needs the full school app — please ask your school office.', { error: true });
        return;
      }
      await registerDevice(Platform.OS, `${Platform.OS} phone`);
      toast('Phone registered — your principal will approve it shortly');
      dev.reload();
    } catch (e) {
      toast((e as Error).message, { error: true });
    } finally {
      setBusy(false);
    }
  }

  const card = (icon: IconName, tone: 'primary' | 'warning' | 'success', title: string, text: string, action?: React.ReactNode) => (
    <View style={{ backgroundColor: t.colors.elevation.level1, borderRadius: radius.xl, padding: space.lg, marginBottom: space.md, ...elev(t, 1), ...cardEdge(t) }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: space.md }}>
        <IconBadge icon={icon} tone={tone} />
        <View style={{ flex: 1 }}>
          <Text variant="titleMedium" style={{ fontWeight: '700', color: t.colors.onSurface }}>{title}</Text>
          <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant }}>{text}</Text>
        </View>
        {status === 'active' ? <Icon name="check-decagram" size={22} color={t.custom.success} /> : null}
      </View>
      {action ? <View style={{ marginTop: space.md }}>{action}</View> : null}
    </View>
  );

  if (status === 'pending') {
    return card('clock-outline', 'warning', 'Waiting for approval', 'Your principal needs to approve this phone before you can mark attendance with it.');
  }
  if (status === 'active') {
    return card('shield-check-outline', 'success', 'Biometric attendance ready', 'This phone is approved. You’ll confirm with your face or fingerprint when you check in.');
  }
  return card('fingerprint', 'primary', 'Set up biometric attendance',
    'Your school asks staff to confirm attendance with their phone. Register this phone, then your principal approves it.',
    <Button mode="contained" icon="fingerprint" loading={busy} disabled={busy} onPress={enroll}>Register this phone</Button>);
}
