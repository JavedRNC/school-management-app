import * as DocumentPicker from 'expo-document-picker';
import { useEffect, useState } from 'react';
import { Image, Platform, View } from 'react-native';
import { Button, HelperText, Text } from 'react-native-paper';

import { api, ApiError, getBaseUrl } from '@/lib/api';
import { haptic } from '@/lib/feedback';
import { radius, space, useAppTheme } from '@/lib/theme';

const MAX_BYTES = 10 * 1024 * 1024;

/**
 * Pick an image and upload it to /uploads/image, then hand the stored /media URL back via onChange.
 * Works on the app (expo-document-picker → a file: uri) and the PWA (a blob: uri we fetch into a Blob).
 * The server resizes/compresses and returns the URL, so the caller just stores what onChange gives it.
 */
export function ImageUpload({ kind, value, onChange, label = 'Picture (optional)' }: {
  kind: string;
  value: string;
  onChange: (url: string) => void;
  label?: string;
}) {
  const t = useAppTheme();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [hint, setHint] = useState('');

  useEffect(() => {
    let on = true;
    api<{ recommended: string }>('/uploads/hint', { params: { kind } })
      .then((r) => { if (on) setHint(r.recommended); })
      .catch(() => { /* the hint is optional */ });
    return () => { on = false; };
  }, [kind]);

  async function pick() {
    setErr('');
    let res: DocumentPicker.DocumentPickerResult;
    try {
      res = await DocumentPicker.getDocumentAsync({ type: 'image/*', copyToCacheDirectory: true, multiple: false });
    } catch {
      setErr('Could not open the picker. Please try again.');
      return;
    }
    if (res.canceled || !res.assets?.length) return;
    const a = res.assets[0];
    if (a.mimeType && !a.mimeType.startsWith('image/')) { setErr('Choose an image file (JPG or PNG).'); return; }
    if (a.size && a.size > MAX_BYTES) { setErr('That image is over 10 MB — pick a smaller one.'); return; }

    const form = new FormData();
    form.append('kind', kind);
    if (Platform.OS === 'web') {
      const blob = await (await fetch(a.uri)).blob();
      form.append('file', blob, a.name || 'image.jpg');
    } else {
      // React Native's fetch accepts this {uri,name,type} shape for multipart file parts.
      form.append('file', { uri: a.uri, name: a.name || 'image.jpg', type: a.mimeType || 'image/jpeg' } as unknown as Blob);
    }

    setBusy(true);
    try {
      const r = await api<{ url: string }>('/uploads/image', { body: form });
      onChange(r.url);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : 'Could not upload that photo.');
    } finally {
      setBusy(false);
    }
  }

  const src = value ? (value.startsWith('/') ? `${getBaseUrl()}${value}` : value) : '';

  return (
    <View style={{ marginBottom: space.md }}>
      <Text variant="labelLarge" style={{ color: t.colors.onSurfaceVariant, marginBottom: 6 }}>{label}</Text>
      {src ? (
        <Image
          source={{ uri: src }}
          resizeMode="cover"
          accessibilityLabel="Current picture"
          style={{ width: '100%', height: 140, borderRadius: radius.md, marginBottom: space.sm, backgroundColor: t.colors.surfaceVariant }}
        />
      ) : null}
      <View style={{ flexDirection: 'row', gap: space.sm, alignItems: 'center' }}>
        <Button mode="contained-tonal" icon={src ? 'image-edit' : 'image-plus'} loading={busy} disabled={busy}
          onPress={() => { haptic.tap(); pick(); }}>
          {src ? 'Change photo' : 'Upload photo'}
        </Button>
        {src ? (
          <Button mode="text" disabled={busy} onPress={() => { haptic.tap(); onChange(''); }}>Remove</Button>
        ) : null}
      </View>
      <HelperText type={err ? 'error' : 'info'} visible={!!(err || hint)}>{err || hint}</HelperText>
    </View>
  );
}
