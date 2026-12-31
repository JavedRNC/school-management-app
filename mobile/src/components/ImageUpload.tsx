import * as DocumentPicker from 'expo-document-picker';
import { useEffect, useRef, useState } from 'react';
import { Image, Platform, View } from 'react-native';
import { Button, Dialog, HelperText, Text } from 'react-native-paper';

import { TopLayer } from '@/components/ui';
import { api, ApiError, getBaseUrl } from '@/lib/api';
import { haptic } from '@/lib/feedback';
import { MAX_PHOTO_BYTES, photoWarnings, TOO_BIG, type PhotoSpec } from '@/lib/photo';
import { radius, space, useAppTheme } from '@/lib/theme';

/** What the server answers for an uploaded photo: the copy to show (url), for banners also the filled copy. */
export type Uploaded = { url: string; fill_url?: string; width?: number; height?: number };

function photoSize(uri: string): Promise<[number, number]> {
  return new Promise((done) => {
    Image.getSize(uri, (w, h) => done([w, h]), () => done([0, 0]));        // unreadable here: the server still checks it
  });
}

/**
 * Pick an image and upload it to /uploads/image, then hand the stored /media URL back via onChange.
 * Works on the app (expo-document-picker → a file: uri) and the PWA (a blob: uri we fetch into a Blob).
 * Photos up to 10 MB go up at full quality: the server keeps the photo as taken and makes a sharp copy for the screen.
 * If the photo's shape or size won't fit its spot, the person is told what will happen and picks Cancel or Upload anyway.
 */
export function ImageUpload({ kind, value, onChange, onUploaded, label = 'Picture (optional)', showPreview = true }: {
  kind: string;
  value: string;
  onChange: (url: string) => void;
  onUploaded?: (r: Uploaded) => void;
  label?: string;
  showPreview?: boolean;
}) {
  const t = useAppTheme();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [hint, setHint] = useState('');
  const [spec, setSpec] = useState<PhotoSpec | null>(null);
  const [warn, setWarn] = useState<string[] | null>(null);
  const answer = useRef<(ok: boolean) => void>(() => {});

  useEffect(() => {
    let on = true;
    api<{ recommended: string } & PhotoSpec>('/uploads/hint', { params: { kind } })
      .then((r) => { if (on) { setHint(r.recommended); setSpec(r.width ? r : null); } })
      .catch(() => { /* the hint is optional */ });
    return () => { on = false; };
  }, [kind]);

  const ask = (lines: string[]) => new Promise<boolean>((done) => { answer.current = done; setWarn(lines); });
  const close = (ok: boolean) => { setWarn(null); answer.current(ok); };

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
    if (a.mimeType && !a.mimeType.startsWith('image/')) { setErr('Choose an image file (JPG, PNG or WebP).'); return; }
    if (a.size && a.size > MAX_PHOTO_BYTES) { setErr(TOO_BIG); haptic.error(); return; }
    const [w, h] = await photoSize(a.uri);
    const lines = photoWarnings(w, h, spec);
    if (lines.length && !(await ask(lines))) return;

    const form = new FormData();
    form.append('kind', kind);
    if (Platform.OS === 'web') {
      const blob = await (await fetch(a.uri)).blob();
      if (blob.size > MAX_PHOTO_BYTES) { setErr(TOO_BIG); return; }
      form.append('file', blob, a.name || 'image.jpg');
    } else {
      // React Native's fetch accepts this {uri,name,type} shape for multipart file parts.
      form.append('file', { uri: a.uri, name: a.name || 'image.jpg', type: a.mimeType || 'image/jpeg' } as unknown as Blob);
    }

    setBusy(true);
    try {
      const r = await api<Uploaded>('/uploads/image', { body: form });
      onChange(r.url);
      onUploaded?.(r);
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
      {src && showPreview ? (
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

      <TopLayer visible={!!warn} onDismiss={() => close(false)}>
        <Dialog visible={!!warn} onDismiss={() => close(false)}>
          <Dialog.Icon icon="image-size-select-large" />
          <Dialog.Title style={{ textAlign: 'center' }}>Check this photo</Dialog.Title>
          <Dialog.Content style={{ gap: space.sm }}>
            {(warn ?? []).map((m) => <Text key={m} variant="bodyMedium">{m}</Text>)}
          </Dialog.Content>
          <Dialog.Actions>
            <Button onPress={() => close(false)}>Cancel</Button>
            <Button mode="contained" onPress={() => close(true)}>Upload anyway</Button>
          </Dialog.Actions>
        </Dialog>
      </TopLayer>
    </View>
  );
}
