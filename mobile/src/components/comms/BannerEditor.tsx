import { useEffect, useState } from 'react';
import { Image, Pressable, View } from 'react-native';
import { Button, Dialog, HelperText, Switch, Text } from 'react-native-paper';
import { TextInput } from '@/components/Field';

import { ImageUpload, type Uploaded } from '@/components/ImageUpload';
import { FilterChips, Icon, Sheet, TopLayer } from '@/components/ui';
import { api } from '@/lib/api';
import { haptic } from '@/lib/feedback';
import { radius, space, useAppTheme } from '@/lib/theme';
import type { Banner, BannerColor, SchoolClass } from '@/lib/types';

import { BANNER_RATIO, BannerCard, imageUri } from './BannerCard';
import { AUDIENCE_OPTIONS, bannerGradient, COLOR_KEYS, isoIn } from './util';

export interface BannerBody {
  title: string;
  text: string;
  image_url: string;
  color: BannerColor;
  roles: string[];
  class_ids: number[];
  start_date: string | null;
  end_date: string | null;
  popup: boolean;
  sort: number;
}

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

/** Create / edit a banner (school or platform). */
export function BannerEditor({ visible, onDismiss, initial, allowImages, showClasses, onSave }: {
  visible: boolean; onDismiss: () => void; initial: Banner | null; allowImages: boolean; showClasses: boolean;
  onSave: (body: BannerBody) => Promise<void>;
}) {
  const t = useAppTheme();
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [image, setImage] = useState('');
  const [color, setColor] = useState<BannerColor>('primary');
  const [aud, setAud] = useState('all');
  const [classIds, setClassIds] = useState<number[]>([]);
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [popup, setPopup] = useState(false);
  const [sort, setSort] = useState('0');
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [busy, setBusy] = useState(false);
  const [touched, setTouched] = useState(false);
  const [shapes, setShapes] = useState<{ fit: string; fill: string } | null>(null);   // the two versions of a photo just uploaded
  const [review, setReview] = useState(false);                                         // the last look before publishing

  useEffect(() => {
    if (!visible) return;
    const b = initial;
    setTitle(b?.title ?? ''); setText(b?.text ?? ''); setImage(b?.image_url ?? ''); setColor(b?.color ?? 'primary');
    const match = AUDIENCE_OPTIONS.find((o) => JSON.stringify([...o.roles].sort()) === JSON.stringify([...(b?.roles ?? [])].sort()));
    setAud(match?.value ?? 'all');
    setClassIds(b?.class_ids ?? []); setStart(b?.start_date ?? ''); setEnd(b?.end_date ?? '');
    setPopup(b?.popup ?? false); setSort(String(b?.sort ?? 0)); setTouched(false); setShapes(null); setReview(false);
    if (showClasses) api<SchoolClass[]>('/classes').then(setClasses).catch(() => setClasses([]));
  }, [visible, initial, showClasses]);

  // Uploaded images come back as a relative /media/… URL; legacy/external links must be https.
  const imageBad = !!image && !image.startsWith('https://') && !image.startsWith('/');
  const startBad = !!start && !DATE_RE.test(start);
  const endBad = !!end && (!DATE_RE.test(end) || (!!start && DATE_RE.test(start) && end < start));
  const valid = title.trim() && !imageBad && !startBad && !endBad;
  const roles = AUDIENCE_OPTIONS.find((o) => o.value === aud)?.roles ?? [];
  const forStudents = aud === 'all' || aud === 'parent' || aud === 'student';

  const who = AUDIENCE_OPTIONS.find((o) => o.value === aud)?.label.toLowerCase() ?? 'everyone';
  const preview = { title: title.trim(), text: text.trim(), image_url: allowImages ? image.trim() : '', color };

  function check() {
    setTouched(true);
    if (!valid) return haptic.error();
    setReview(true);
  }

  async function save() {
    setReview(false);
    setBusy(true);
    try {
      await onSave({
        title: title.trim(), text: text.trim(), image_url: allowImages ? image.trim() : '', color, roles,
        class_ids: forStudents ? classIds : [], start_date: start || null, end_date: end || null, popup, sort: Number(sort) || 0,
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet visible={visible} onDismiss={onDismiss} title={initial ? 'Edit banner' : 'New banner'}>
      <Text variant="labelMedium" style={{ color: t.colors.onSurfaceVariant, marginBottom: 6 }}>How {who} will see it</Text>
      <BannerCard banner={preview} style={{ marginBottom: space.md }} />
      <TextInput mode="outlined" label="Title" value={title} onChangeText={setTitle} maxLength={120} error={touched && !title.trim()} />
      <HelperText type="error" visible={touched && !title.trim()}>Title is required</HelperText>
      <TextInput mode="outlined" label="Message (optional)" value={text} onChangeText={setText} multiline maxLength={600}
        style={{ minHeight: 80, marginBottom: space.md }} />

      <Text variant="labelLarge" style={{ color: t.colors.onSurfaceVariant, marginBottom: 6 }}>Colour</Text>
      <View style={{ flexDirection: 'row', gap: space.md, marginBottom: space.md }}>
        {COLOR_KEYS.map((k) => {
          const [c1, c2] = bannerGradient(t, k);
          const on = k === color;
          return (
            <Pressable key={k} onPress={() => { haptic.tap(); setColor(k); }} accessibilityLabel={`Colour ${k}`}
              style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: c1, borderWidth: on ? 3 : 0, borderColor: t.colors.onSurface,
                alignItems: 'center', justifyContent: 'center', shadowColor: c2, shadowOpacity: on ? 0.6 : 0, shadowRadius: 8, elevation: on ? 4 : 0 }}>
              {on ? <Icon name="check" size={20} color="#fff" /> : null}
            </Pressable>
          );
        })}
      </View>

      {allowImages ? (
        <>
          <ImageUpload kind="banner" value={image} onChange={(v) => { setImage(v); if (!v) setShapes(null); }} showPreview={false}
            onUploaded={(r: Uploaded) => setShapes(r.fill_url ? { fit: r.url, fill: r.fill_url } : null)} label="Banner image (optional)" />
          {shapes && image ? (
            <FilterChips label="How the photo fits the banner" value={image === shapes.fill ? 'fill' : 'fit'}
              options={[{ label: 'Whole photo', value: 'fit' }, { label: 'Fill the banner', value: 'fill' }]}
              onChange={(v) => setImage(v === 'fill' ? shapes.fill : shapes.fit)} />
          ) : null}
        </>
      ) : (
        <View style={{ flexDirection: 'row', gap: space.sm, alignItems: 'center', backgroundColor: t.colors.surfaceVariant, borderRadius: radius.md,
          padding: space.md, marginBottom: space.md }}>
          <Icon name="lock-outline" size={18} color={t.colors.onSurfaceVariant} />
          <Text variant="bodySmall" style={{ flex: 1, color: t.colors.onSurfaceVariant }}>Image banners are part of the Communication module.</Text>
        </View>
      )}

      <FilterChips label="Who sees it" options={AUDIENCE_OPTIONS.map((o) => ({ label: o.label, value: o.value }))} value={aud} onChange={setAud} />
      {showClasses && forStudents && classes.length ? (
        <View style={{ marginBottom: space.md }}>
          <Text variant="labelLarge" style={{ color: t.colors.onSurfaceVariant, marginBottom: 6 }}>
            Classes {classIds.length ? `(${classIds.length})` : '(all)'} — for students & parents
          </Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
            {classes.map((c) => {
              const on = classIds.includes(c.id);
              return (
                <Pressable key={c.id} onPress={() => { haptic.tap(); setClassIds((ids) => (on ? ids.filter((x) => x !== c.id) : [...ids, c.id])); }}
                  style={{ paddingHorizontal: 12, paddingVertical: 6, borderRadius: radius.pill, borderWidth: 1,
                    borderColor: on ? t.colors.primary : t.colors.outlineVariant, backgroundColor: on ? t.colors.secondaryContainer : 'transparent' }}>
                  <Text variant="labelLarge" style={{ color: t.colors.onSurface }}>{c.name}</Text>
                </Pressable>
              );
            })}
          </View>
        </View>
      ) : null}

      <View style={{ flexDirection: 'row', gap: space.sm }}>
        <TextInput mode="outlined" label="Show from" value={start} onChangeText={setStart} placeholder="YYYY-MM-DD" style={{ flex: 1 }} error={startBad} />
        <TextInput mode="outlined" label="Until" value={end} onChangeText={setEnd} placeholder="YYYY-MM-DD" style={{ flex: 1 }} error={endBad} />
      </View>
      <HelperText type={startBad || endBad ? 'error' : 'info'} visible>
        {startBad || endBad ? 'Use YYYY-MM-DD; "Until" can’t be before "Show from"' : 'Leave empty to show right away / with no end date'}
      </HelperText>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: space.md }}>
        {([['Starts today', () => setStart(isoIn(0))], ['Ends in 7 days', () => setEnd(isoIn(7))], ['Ends in 30 days', () => setEnd(isoIn(30))],
          ['No end', () => setEnd('')]] as [string, () => void][]).map(([label, fn]) => (
          <Button key={label} compact mode="outlined" onPress={() => { haptic.tap(); fn(); }}>{label}</Button>
        ))}
      </View>

      <View style={{ flexDirection: 'row', alignItems: 'center', gap: space.md, marginBottom: space.sm }}>
        <View style={{ flex: 1 }}>
          <Text variant="bodyLarge" style={{ color: t.colors.onSurface }}>Show as pop-up once</Text>
          <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant }}>Opens over the app the next time each person opens it</Text>
        </View>
        <Switch value={popup} onValueChange={setPopup} />
      </View>
      <TextInput mode="outlined" label="Order (lower shows first)" value={sort} onChangeText={(v) => setSort(v.replace(/[^0-9]/g, ''))}
        keyboardType="number-pad" style={{ marginBottom: space.md }} />
      <Button mode="contained" icon="check" onPress={check} loading={busy} disabled={busy} contentStyle={{ paddingVertical: 6 }}>
        {initial ? 'Save changes' : 'Publish banner'}
      </Button>

      <TopLayer visible={review} onDismiss={() => setReview(false)}>
        <Dialog visible={review} onDismiss={() => setReview(false)}>
          <Dialog.Title>{initial ? 'Publish these changes?' : 'Publish this banner?'}</Dialog.Title>
          <Dialog.Content>
            <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant, marginBottom: 6 }}>How {who} will see it on the home screen</Text>
            <BannerCard banner={preview} />
            {popup ? (
              <>
                <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant, marginTop: space.md, marginBottom: 6 }}>The pop-up, shown once</Text>
                <View style={{ borderRadius: radius.lg, overflow: 'hidden', borderWidth: 1, borderColor: t.colors.outlineVariant, paddingBottom: space.sm }}>
                  {preview.image_url && imageUri(preview.image_url) ? (
                    <Image source={{ uri: imageUri(preview.image_url)! }} resizeMode="cover" accessibilityLabel="Pop-up photo"
                      style={{ width: '100%', aspectRatio: BANNER_RATIO }} />
                  ) : null}
                  <Text variant="titleMedium" style={{ paddingHorizontal: space.md, marginTop: space.sm }}>{preview.title}</Text>
                  {preview.text ? <Text variant="bodySmall" style={{ paddingHorizontal: space.md }}>{preview.text}</Text> : null}
                </View>
              </>
            ) : null}
          </Dialog.Content>
          <Dialog.Actions>
            <Button onPress={() => setReview(false)}>Cancel</Button>
            <Button mode="contained" onPress={save}>Publish</Button>
          </Dialog.Actions>
        </Dialog>
      </TopLayer>
    </Sheet>
  );
}
