// "Me" tab card for turning on Web Push in the installed PWA. Renders nothing on native (phones use expo-notifications)
// or where push isn't supported. On iOS the app must be opened from the Home Screen before notifications can be enabled.
import { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Button, Text } from 'react-native-paper';

import { space, useAppTheme } from '@/lib/theme';
import { enablePush, isIOS, isStandalone, isSubscribed, permission, pushSupported } from '@/lib/webpush';

import { IconBadge, Panel } from './ui';

type State = 'checking' | 'hidden' | 'on' | 'enable' | 'install';

export function NotificationSetup() {
  const t = useAppTheme();
  const [state, setState] = useState<State>('checking');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  useEffect(() => {
    let alive = true;
    (async () => {
      if (!pushSupported()) {
        // iOS exposes push only inside the Home-Screen app, so a Safari tab can't subscribe — nudge them to install.
        if (alive) setState(isIOS() && !isStandalone() ? 'install' : 'hidden');
        return;
      }
      const granted = permission() === 'granted';
      const subscribed = await isSubscribed();
      if (!alive) return;
      setState(granted && subscribed ? 'on' : 'enable');
    })();
    return () => { alive = false; };
  }, []);

  if (state === 'checking' || state === 'hidden') return null;

  async function turnOn() {
    setBusy(true);
    const r = await enablePush();
    setBusy(false);
    if (r === 'ok') { setState('on'); setMsg(''); return; }
    setMsg(
      r === 'denied' ? 'Notifications are blocked. Allow them for this app in your browser settings, then try again.'
        : r === 'unconfigured' ? 'Notifications aren’t switched on for your school yet.'
          : 'Could not turn on notifications — please try again.',
    );
  }

  const body =
    state === 'on' ? 'You’ll get alerts for notices, fees and more.'
      : state === 'enable' ? 'Get alerts for notices, fees, attendance and more — right on this device.'
        : 'To get alerts, add VidyaMesh to your Home Screen: tap Share, choose “Add to Home Screen”, then open it from there.';

  return (
    <Panel>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: space.md }}>
        <IconBadge icon={state === 'on' ? 'bell-check-outline' : 'bell-outline'} tone="primary" size={38} />
        <View style={{ flex: 1 }}>
          <Text variant="titleSmall" style={{ fontWeight: '700', color: t.colors.onSurface }}>
            {state === 'on' ? 'Notifications are on' : 'Notifications'}
          </Text>
          <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant }}>{body}</Text>
          {msg ? <Text variant="bodySmall" style={{ color: t.colors.error, marginTop: 4 }}>{msg}</Text> : null}
        </View>
      </View>
      {state === 'enable' ? (
        <Button mode="contained-tonal" onPress={turnOn} loading={busy} disabled={busy}
          style={{ marginTop: space.sm }} icon="bell-ring-outline">
          Turn on notifications
        </Button>
      ) : null}
    </Panel>
  );
}
