import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';
import { Button, Dialog, Text } from 'react-native-paper';
import { TextInput } from '@/components/Field';

import { api, cleanUrl, DEFAULT_URL, getBaseUrl, isCustomServer, tryServer, setToken } from '@/lib/api';
import { ROLE_LABEL, useAuth, useCan } from '@/lib/auth';
import { registerPush } from '@/lib/push';
import { haptic, useToast } from '@/lib/feedback';
import { space, Tone, useAppTheme, useThemePref } from '@/lib/theme';
import type { User } from '@/lib/types';

import { AppearanceSheet, themeName } from './AppearanceSheet';
import { useOps } from './OpsGrid';
import { APP_NAME_LABEL } from './UpdateGate';
import { NotificationSetup } from './NotificationSetup';
import { StatusBanner } from './StatusBanner';
import { FadeIn, Hero, IconBadge, IconName, Panel, Row, Screen, Sheet, ToneChip, UserAvatar, TopLayer } from './ui';

type Link = { title: string; desc: string; icon: IconName; to: string };
const LINK_TONES: Tone[] = ['primary', 'warning', 'success'];

/** "Me" hub: profile card, school status, links to settings/calendar/etc., password and logout. */
const OP_DESC: Record<string, string> = {
  fees: 'Dues, payments and receipts',
  leaves: 'Apply, approve and track leave',
  staff: 'GPS check-in, daily board, reports',
  transport: 'Buses, routes, stops and riders',
  polls: 'Consent forms and polls',
  banners: 'Home-screen announcements',
};

export function ProfileView({ extra }: { extra?: string }) {
  const t = useAppTheme();
  const toast = useToast();
  const { user, school, logout, setUser } = useAuth();
  const canSettings = useCan('settings', 'view');
  const ops = useOps();
  const [pwOpen, setPwOpen] = useState(false);
  const [confirmOut, setConfirmOut] = useState(false);
  const [oldPw, setOld] = useState('');
  const [newPw, setNew] = useState('');
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [srvOpen, setSrvOpen] = useState(false);
  const [lookOpen, setLookOpen] = useState(false);
  const { kind } = useThemePref();
  const [srv, setSrv] = useState('');
  if (!user) return null;
  const isAdmin = user.role === 'admin';

  /** Admin only: sign out and try another server; it is kept once the Admin signs in there. */
  async function switchServer(url: string) {
    const next = cleanUrl(url);
    if (next && !/^https?:\/\//i.test(next)) return toast('The address must start with https://', { error: true });
    if ((next || cleanUrl(DEFAULT_URL)) === cleanUrl(getBaseUrl())) return setSrvOpen(false);
    setSrvOpen(false);
    await logout();
    tryServer(next);
    router.replace('/login');
  }


  async function change() {
    const minLen = user!.role === 'student' || user!.role === 'parent' ? 6 : 8;
    if (newPw.length < minLen) return toast(`New password must be at least ${minLen} characters`, { error: true });
    setBusy(true);
    try {
      const u = await api<User & { token?: string }>('/auth/password', { body: { old_password: oldPw, new_password: newPw } });
      if (u.token) await setToken(u.token);     // the old session ended with the old password
      setUser(u);
      void registerPush();
      setOld(''); setNew(''); setPwOpen(false);
      toast('Password updated');
    } catch (e) {
      toast((e as Error).message, { error: true });
    } finally {
      setBusy(false);
    }
  }

  const isPrincipal = user.role === 'principal';
  const links: Link[] = [];
  if (user.role === 'admin') {
    links.push({ title: 'Onboarding requests', desc: 'Schools asking to join VidyaMesh', icon: 'inbox-arrow-down-outline', to: '/admin-requests' });
    links.push({ title: 'App updates', desc: 'Update popup: optional or forced', icon: 'cellphone-arrow-down', to: '/admin-updates' });
  }
  if (school) {
    links.push({ title: 'School calendar', desc: 'Holidays, vacations & events', icon: 'calendar-month-outline', to: '/more/calendar' });
    for (const o of ops) links.push({ title: o.label, desc: OP_DESC[o.key] ?? '', icon: o.icon, to: o.path });
    if (canSettings) {
      links.push({ title: 'School settings', desc: 'Profile & working days', icon: 'cog-outline', to: '/more/settings' });
      links.push({ title: 'Archive', desc: 'Restore archived items', icon: 'archive-outline', to: '/more/archive' });
    }
    if (isPrincipal) {
      links.push({ title: 'Import & backup', desc: 'Excel template, import, full backup & restore', icon: 'database-sync-outline', to: '/more/data' });
    }
    if (isPrincipal || canSettings) {
      links.push({ title: 'Privacy & audit log', desc: 'What support can see · activity history', icon: 'shield-lock-outline', to: '/more/privacy' });
      if (school.subscription) links.push({ title: 'Plan & usage', desc: `${school.subscription.plan ?? 'Custom'} plan`, icon: 'card-account-details-star-outline', to: '/more/plan' });
    }
  }

  return (
    <Screen header={
      <Hero title="Me" compact>
        <FadeIn>
          <Panel style={{ marginBottom: 0 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: space.md }}>
              <UserAvatar name={user.name} size={64} photoUrl={user.photo_url} />
              <View style={{ flex: 1 }}>
                <Text variant="titleLarge" style={{ fontWeight: '700', color: t.colors.onSurface }} numberOfLines={2}>{user.name}</Text>
                <Text variant="bodyMedium" style={{ color: t.colors.onSurfaceVariant }}>Login ID: {user.login_id}</Text>
                <View style={{ flexDirection: 'row', gap: 6, marginTop: 6, flexWrap: 'wrap' }}>
                  <ToneChip text={ROLE_LABEL[user.role]} tone="warning" icon="shield-account-outline" compact={false} />
                  {extra ? <ToneChip text={extra} tone="primary" compact={false} /> : null}
                </View>
              </View>
            </View>
            {school ? (
              <View style={{ marginTop: space.md, paddingTop: space.md, borderTopWidth: 0.5, borderTopColor: t.colors.outlineVariant }}>
                <Text variant="titleSmall" style={{ fontWeight: '700', color: t.colors.onSurface }}>{school.name}</Text>
                <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant }}>School code {school.code}</Text>
              </View>
            ) : null}
          </Panel>
        </FadeIn>
      </Hero>
    }>
      <View style={{ height: space.lg }} />
      <StatusBanner />
      <NotificationSetup />
      {links.length ? (
        <FadeIn index={1}>
          <Panel style={{ paddingVertical: 0 }}>
            <View style={{ marginVertical: -space.sm }}>
              {links.map((l, i) => (
                <Row key={l.to} title={l.title} subtitle={l.desc} divider={i < links.length - 1}
                  left={<IconBadge icon={l.icon} tone={LINK_TONES[i % LINK_TONES.length]} size={38} />}
                  onPress={() => router.push(l.to as '/more/calendar')} />
              ))}
            </View>
          </Panel>
        </FadeIn>
      ) : null}
      <FadeIn index={2}>
        <Panel style={{ paddingVertical: 0 }}>
          <View style={{ marginVertical: -space.sm }}>
            <Row title="Change password" left={<IconBadge icon="lock-reset" tone="neutral" size={38} />} onPress={() => setPwOpen(true)} />
            {isAdmin ? (
              <Row title="Server" subtitle={`${getBaseUrl()}${isCustomServer() ? ' · not the normal server' : ''}`}
                left={<IconBadge icon="server-network" tone="neutral" size={38} />} onPress={() => { setSrv(getBaseUrl()); setSrvOpen(true); }} />
            ) : null}
            <Row title="Appearance" subtitle={`${themeName(kind)}${kind === 'chalk' ? ' · follows your phone’s dark mode' : ''}`} divider={false}
              left={<IconBadge icon="palette-outline" tone="neutral" size={38} />} onPress={() => setLookOpen(true)} />
          </View>
        </Panel>
      </FadeIn>
      <FadeIn index={3}>
        <Button mode="contained-tonal" icon="logout" onPress={() => setConfirmOut(true)} buttonColor={t.colors.errorContainer} textColor={t.colors.onErrorContainer}
          contentStyle={{ paddingVertical: 6 }}>Log out</Button>
      </FadeIn>
      <Text variant="labelSmall" style={{ textAlign: 'center', color: t.colors.outline, marginTop: space.lg }}>{APP_NAME_LABEL}</Text>

      <AppearanceSheet visible={lookOpen} onDismiss={() => setLookOpen(false)} />
      <Sheet visible={pwOpen} onDismiss={() => setPwOpen(false)} title="Change password">
        <TextInput mode="outlined" label="Current password" value={oldPw} onChangeText={setOld} secureTextEntry={!show} style={{ marginBottom: space.md }} />
        <TextInput mode="outlined" label="New password" value={newPw} onChangeText={setNew} secureTextEntry={!show}
          right={<TextInput.Icon icon={show ? 'eye-off' : 'eye'} onPress={() => setShow((s) => !s)} />} />
        <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant, marginVertical: space.sm }}>At least {user.role === 'student' || user.role === 'parent' ? 6 : 8} characters, not the same as your login ID.</Text>
        <Button mode="contained" onPress={change} loading={busy} contentStyle={{ paddingVertical: 6 }}>Update password</Button>
      </Sheet>
      <Sheet visible={srvOpen} onDismiss={() => setSrvOpen(false)} title="Server">
        <Text variant="bodyMedium" style={{ color: t.colors.onSurfaceVariant, marginBottom: space.md }}>
          Only you (Admin) can see or change this. Changing it logs you out; the new server is kept on this phone after you sign in on it as Admin.
        </Text>
        <TextInput mode="outlined" label="Server address" value={srv} onChangeText={setSrv} autoCapitalize="none" autoCorrect={false} keyboardType="url" />
        <Button mode="contained" onPress={() => switchServer(srv)} style={{ marginTop: space.md }} contentStyle={{ paddingVertical: 6 }}>Log out and switch</Button>
        {isCustomServer() ? <Button onPress={() => switchServer('')} style={{ marginTop: space.sm }}>Go back to the normal server</Button> : null}
      </Sheet>
      <TopLayer visible={confirmOut} onDismiss={() => setConfirmOut(false)}>
        <Dialog visible={confirmOut} onDismiss={() => setConfirmOut(false)}>
          <Dialog.Icon icon="logout" />
          <Dialog.Title style={{ textAlign: 'center' }}>Log out?</Dialog.Title>
          <Dialog.Actions>
            <Button onPress={() => setConfirmOut(false)}>Cancel</Button>
            <Button onPress={() => { setConfirmOut(false); logout(); router.replace('/login'); }}>Log out</Button>
          </Dialog.Actions>
        </Dialog>
      </TopLayer>
    </Screen>
  );
}
