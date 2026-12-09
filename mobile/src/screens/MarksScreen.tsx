import { useLocalSearchParams } from 'expo-router';
import { ReactNode, useContext, useEffect, useMemo, useRef, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Keyboard, View } from 'react-native';
import { Button, Text } from 'react-native-paper';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { TextInput } from '@/components/Field';

import { subjectIcon } from '@/components/TimetableView';
import { EmptyState, ErrorState, Hero, Icon, LoadingCards, Panel, Screen, StackedContext, ToneChip, UserAvatar } from '@/components/ui';
import { SelectField } from '@/components/SelectField';
import { api } from '@/lib/api';
import { useAuth, usePerm } from '@/lib/auth';
import { haptic, useToast } from '@/lib/feedback';
import { cardEdge, gradeOf, pctTone, radius, space, toneColors, useAppTheme } from '@/lib/theme';
import type { Assignment, Exam, MarkRow } from '@/lib/types';
import { useLoad } from '@/lib/useLoad';

export default function MarksScreen() {
  const params = useLocalSearchParams<{ class_id?: string }>();
  const t = useAppTheme();
  const base = useLoad(async () => {
    const [assignments, exams] = await Promise.all([api<Assignment[]>('/assignments'), api<Exam[]>('/exams')]);
    return { assignments, exams };
  });
  const [aid, setAid] = useState<number | null>(null);
  const [examId, setExamId] = useState<number | null>(null);
  const firstA = base.data?.assignments.find((x) => !params.class_id || x.class_id === Number(params.class_id)) ?? base.data?.assignments[0];
  const a = base.data?.assignments.find((x) => x.id === (aid ?? firstA?.id));
  const exam = base.data?.exams.find((e) => e.id === (examId ?? base.data?.exams[0]?.id));

  const pickers = base.data ? (
    <View style={{ paddingHorizontal: space.lg, marginTop: space.lg }}>
      <SelectField label="Exam" options={base.data.exams.map((e) => ({ label: e.name, value: e.id, icon: 'file-document-outline' as const }))} value={exam?.id} onChange={setExamId} />
      <SelectField label="Class & subject" value={a?.id} onChange={setAid}
        options={base.data.assignments.map((x) => ({ label: `${x.class_name} · ${x.subject_name}`, value: x.id, icon: subjectIcon(x.subject_name) }))} />
    </View>
  ) : null;

  if (base.error) return <Screen header={<Hero title="Marks" compact />}><ErrorState message={base.error} onRetry={base.reload} /></Screen>;
  if (!base.data) return <Screen header={<Hero title="Marks" compact />}><LoadingCards /></Screen>;
  if (!base.data.assignments.length) return <Screen header={<Hero title="Marks" compact />}><EmptyState icon="book-off-outline" title="No subjects assigned" text="Ask the principal to assign you a subject." /></Screen>;
  if (!base.data.exams.length) return <Screen header={<Hero title="Marks" compact />}><EmptyState icon="file-document-outline" title="No exams yet" text="The principal creates exams in Classes → Setup." /></Screen>;

  return (
    <View style={{ flex: 1, backgroundColor: t.colors.background }}>
      {a && exam ? <MarkSheet key={`${a.id}-${exam.id}`} a={a} exam={exam} pickers={pickers} /> : null}
    </View>
  );
}

function MarkSheet({ a, exam, pickers }: { a: Assignment; exam: Exam; pickers: ReactNode }) {
  const { user, school } = useAuth();
  const examsLevel = usePerm('exams');
  const manager = !!user && ['principal', 'vice_principal', 'coordinator'].includes(user.role);
  const canEdit = (!manager || examsLevel === 'edit') && school?.can_write !== false;
  const t = useAppTheme();
  const toast = useToast();
  const insets = useSafeAreaInsets();
  const stacked = useContext(StackedContext);
  const barPad = stacked ? Math.max(space.md, insets.bottom) : space.md;   // tabs already clear the bottom inset
  // The save bar steps aside while typing so it never sits on top of the row being filled in.
  const [typing, setTyping] = useState(false);
  useEffect(() => {
    const a = Keyboard.addListener('keyboardDidShow', () => setTyping(true));
    const b = Keyboard.addListener('keyboardDidHide', () => setTyping(false));
    return () => { a.remove(); b.remove(); };
  }, []);
  const { data, error, reload } = useLoad(
    () => api<MarkRow[]>('/marks', { params: { exam_id: exam.id, class_id: a.class_id, subject_id: a.subject_id } }), [a.id, exam.id]);
  const [vals, setVals] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [restored, setRestored] = useState(false);
  const refs = useRef<Record<number, { focus: () => void } | null>>({});
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Unsaved marks are kept on THIS device, keyed per teacher + exam + class + subject, so switching tabs or pickers
  // (which unmounts this screen) doesn't lose half-entered marks.
  const draftKey = `marks-draft:v1:${user?.id ?? 0}:${exam.id}:${a.class_id}:${a.subject_id}`;
  const serverVals = () => Object.fromEntries((data ?? []).map((r) => [r.student_id, r.score == null ? '' : String(r.score)]));

  useEffect(() => {
    if (!data) return;
    const base = Object.fromEntries(data.map((r) => [r.student_id, r.score == null ? '' : String(r.score)]));
    let cancelled = false;
    (async () => {
      try {
        const raw = await AsyncStorage.getItem(draftKey);
        if (raw && !cancelled) {
          const d = JSON.parse(raw) as { at?: number; vals?: Record<string, string> };
          const fresh = typeof d.at === 'number' && Date.now() - d.at < 7 * 864e5;   // ignore drafts older than a week
          if (fresh && d.vals) {
            const ids = new Set(data.map((r) => r.student_id));
            const merged: Record<number, string> = { ...base };
            let changed = false;
            for (const [k, v] of Object.entries(d.vals)) {
              const id = Number(k);
              if (ids.has(id) && String(v) !== base[id]) { merged[id] = String(v); changed = true; }
            }
            if (changed) { setVals(merged); setRestored(true); return; }
          }
          AsyncStorage.removeItem(draftKey).catch(() => {});   // stale or empty draft
        }
      } catch { /* a corrupt draft is just ignored */ }
      if (!cancelled) { setVals(base); setRestored(false); }
    })();
    return () => { cancelled = true; };
  }, [data, draftKey]);

  const stats = useMemo(() => {
    const nums = Object.values(vals).filter((v) => v.trim() !== '' && !Number.isNaN(Number(v))).map(Number);
    if (!nums.length) return null;
    const avg = nums.reduce((s, n) => s + n, 0) / nums.length;
    return { n: nums.length, avg, hi: Math.max(...nums), lo: Math.min(...nums), pass: nums.filter((n) => (100 * n) / exam.max_marks >= 33).length };
  }, [vals, exam.max_marks]);

  const dirty = !!data?.some((r) => (r.score == null ? '' : String(r.score)) !== (vals[r.student_id] ?? ''));

  // Keep the on-device draft in step with what's typed: save a little after each change, drop it once nothing is unsaved.
  useEffect(() => {
    if (!data) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      if (dirty) AsyncStorage.setItem(draftKey, JSON.stringify({ at: Date.now(), vals })).catch(() => {});
      else AsyncStorage.removeItem(draftKey).catch(() => {});
    }, 500);
    return () => { if (saveTimer.current) clearTimeout(saveTimer.current); };
  }, [vals, dirty, data, draftKey]);

  async function discardDraft() {
    if (saveTimer.current) clearTimeout(saveTimer.current);
    await AsyncStorage.removeItem(draftKey).catch(() => {});
    setVals(serverVals());
    setRestored(false);
  }

  async function save() {
    if (!data) return;
    const records = [];
    for (const r of data) {
      const v = (vals[r.student_id] ?? '').trim();
      if (!v) continue;
      const n = Number(v);
      if (Number.isNaN(n) || n < 0 || n > exam.max_marks) {
        refs.current[r.student_id]?.focus();
        return toast(`${r.name}: enter 0–${exam.max_marks}`, { error: true });
      }
      records.push({ student_id: r.student_id, score: n });
    }
    if (!records.length) return toast('Enter at least one mark', { error: true });
    setBusy(true);
    try {
      await api('/marks', { body: { exam_id: exam.id, class_id: a.class_id, subject_id: a.subject_id, records } });
      if (saveTimer.current) clearTimeout(saveTimer.current);
      await AsyncStorage.removeItem(draftKey).catch(() => {});
      setRestored(false);
      toast(`${records.length} marks saved`);
      reload();
    } catch (e) {
      toast((e as Error).message, { error: true });
    } finally {
      setBusy(false);
    }
  }

  const header = (
    <>
      <Hero title="Marks" subtitle={`${exam.name} · ${a.subject_name} · Class ${a.class_name}`} compact>
        <View style={{ backgroundColor: t.colors.elevation.level2, borderRadius: radius.xl, paddingVertical: space.md, paddingHorizontal: space.sm, flexDirection: 'row', ...cardEdge(t) }}>
          {[
            { label: 'Entered', value: stats ? `${stats.n}/${data?.length ?? 0}` : `0/${data?.length ?? 0}` },
            { label: 'Average', value: stats ? stats.avg.toFixed(1) : '—' },
            { label: 'Highest', value: stats ? String(stats.hi) : '—' },
            { label: 'Passing', value: stats ? `${stats.pass}` : '—' },
          ].map((s, i) => (
            <View key={s.label} style={{ flex: 1, alignItems: 'center', borderLeftWidth: i ? 1 : 0, borderLeftColor: t.colors.outlineVariant }}>
              <Text variant="headlineSmall" style={{ color: i === 0 ? t.colors.primary : t.colors.onSurface }}>{s.value}</Text>
              <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant }}>{s.label}</Text>
            </View>
          ))}
        </View>
      </Hero>
      {pickers}
    </>
  );

  return (
    <>
      <Screen header={header} footerSpace={110}>
        {error ? <ErrorState message={error} onRetry={reload} /> : null}
        {restored ? (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: space.sm, marginBottom: space.md, paddingVertical: space.sm, paddingLeft: space.md, paddingRight: space.sm,
            backgroundColor: t.colors.secondaryContainer, borderRadius: radius.lg }}>
            <Icon name="content-save-edit-outline" size={20} color={t.colors.onSecondaryContainer} />
            <Text variant="bodyMedium" style={{ flex: 1, color: t.colors.onSecondaryContainer }}>Restored your unsaved marks from this device.</Text>
            <Button mode="text" compact onPress={discardDraft} textColor={t.colors.onSecondaryContainer}>Discard</Button>
          </View>
        ) : null}
        {!data ? <LoadingCards count={5} /> : !data.length ? <EmptyState title="No students in this class" /> : (
          <Panel title={`Out of ${exam.max_marks}`} subtitle={canEdit ? 'Grade updates as you type' : 'View only'} icon="pencil-box-multiple-outline">
            {data.map((r, i) => {
              const raw = vals[r.student_id] ?? '';
              const n = raw === '' ? null : Number(raw);
              const bad = n != null && (Number.isNaN(n) || n > exam.max_marks);
              const pct = n != null && !bad ? (100 * n) / exam.max_marks : null;
              const tone = pct == null ? 'neutral' : pctTone(pct, 50);
              return (
                <View key={r.student_id} style={{ flexDirection: 'row', alignItems: 'center', gap: space.md, paddingVertical: 8, minHeight: 60,
                  borderBottomWidth: i < data.length - 1 ? 0.5 : 0, borderBottomColor: t.colors.outlineVariant }}>
                  <UserAvatar name={r.name} size={40} />
                  <View style={{ flex: 1 }}>
                    <Text variant="bodyLarge" style={{ color: t.colors.onSurface, fontWeight: '500' }} numberOfLines={1}>{r.name}</Text>
                    <Text variant="bodySmall" style={{ color: t.colors.onSurfaceVariant }}>Roll {r.roll_no ?? '-'}</Text>
                  </View>
                  {pct != null ? <ToneChip text={gradeOf(pct)} tone={tone} /> : null}
                  <TextInput mode="outlined" dense value={raw} editable={canEdit} placeholder="—" keyboardType="decimal-pad" returnKeyType={i < data.length - 1 ? 'next' : 'done'}
                    ref={(el: unknown) => { refs.current[r.student_id] = el as { focus: () => void } | null; }}
                    onSubmitEditing={() => refs.current[data[i + 1]?.student_id]?.focus()}
                    blurOnSubmit={i === data.length - 1}
                    onChangeText={(v) => { const c = v.replace(/[^0-9.]/g, ''); if (Number(c) > exam.max_marks) haptic.error(); setVals((s) => ({ ...s, [r.student_id]: c })); }}
                    error={bad} style={{ width: 76, textAlign: 'center', backgroundColor: pct != null ? toneColors(t, tone).bg : undefined }} />
                </View>
              );
            })}
          </Panel>
        )}
      </Screen>
      {data?.length && dirty && canEdit && !typing ? (
        <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: space.lg, paddingTop: space.md, paddingBottom: barPad,
          backgroundColor: t.colors.background, borderTopWidth: 1, borderTopColor: t.custom.cardBorder }}>
          <Button mode="contained" icon="content-save-outline" onPress={save} loading={busy} disabled={busy}
            style={{ borderRadius: 16 }} contentStyle={{ height: 54 }} labelStyle={{ fontSize: 17, lineHeight: 24, fontWeight: '700' }}>
            {busy ? 'Saving…' : 'Save marks'}
          </Button>
        </View>
      ) : null}
    </>
  );
}
