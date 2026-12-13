import { useEffect, useMemo, useState } from 'react';
import { Pressable, View } from 'react-native';
import { Text } from 'react-native-paper';
import { TextInput } from '@/components/Field';

import { Icon, TopLayer } from '@/components/ui';
import { haptic } from '@/lib/feedback';
import { radius, space, useAppTheme } from '@/lib/theme';

// Dates are STORED and sent to the API as ISO (YYYY-MM-DD); only the display/entry here is Indian DD-MM-YYYY.
const pad = (n: number) => String(n).padStart(2, '0');

export function isoToDisplay(iso: string | null | undefined): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec((iso || '').slice(0, 10));
  return m ? `${m[3]}-${m[2]}-${m[1]}` : '';
}

/** Parse a DD-MM-YYYY string to ISO YYYY-MM-DD, or null if it isn't a real calendar date. */
export function displayToIso(s: string): string | null {
  const m = /^(\d{2})-(\d{2})-(\d{4})$/.exec(s.trim());
  if (!m) return null;
  const d = Number(m[1]), mo = Number(m[2]), y = Number(m[3]);
  if (mo < 1 || mo > 12 || d < 1 || d > 31 || y < 1900 || y > 2200) return null;
  const dt = new Date(y, mo - 1, d);
  if (dt.getFullYear() !== y || dt.getMonth() !== mo - 1 || dt.getDate() !== d) return null;   // e.g. 31-02-2020
  return `${m[3]}-${m[2]}-${m[1]}`;
}

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'];

/**
 * A date input in Indian DD-MM-YYYY format. The user can type the date directly (digits auto-format), or tap the
 * calendar icon to pick it from a navigable month grid. `value`/`onChange` use ISO (YYYY-MM-DD); an empty value
 * means "no valid date yet".
 */
export function DateField({ label, value, onChange, disabled, error, style, leftIcon }: {
  label: string; value: string; onChange: (iso: string) => void; disabled?: boolean; error?: boolean; style?: object; leftIcon?: string;
}) {
  const [text, setText] = useState(() => isoToDisplay(value));
  const [open, setOpen] = useState(false);

  // Keep the box in sync when the parent changes value externally (form reset, calendar pick) without clobbering typing.
  useEffect(() => {
    const cur = displayToIso(text) ?? '';
    if (value !== cur) setText(isoToDisplay(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  function onType(raw: string) {
    const digits = raw.replace(/\D/g, '').slice(0, 8);    // DDMMYYYY
    const formatted = [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4, 8)].filter(Boolean).join('-');
    setText(formatted);
    onChange(digits.length ? (displayToIso(formatted) ?? '') : '');
  }

  function pick(iso: string) {
    haptic.tap();
    setText(isoToDisplay(iso));
    onChange(iso);
    setOpen(false);
  }

  return (
    <View style={style}>
      <TextInput mode="outlined" label={label} value={text} onChangeText={onType} disabled={disabled} error={error}
        keyboardType="number-pad" placeholder="DD-MM-YYYY" maxLength={10}
        left={leftIcon ? <TextInput.Icon icon={leftIcon as never} /> : undefined}
        right={<TextInput.Icon icon="calendar" disabled={disabled} forceTextInputFocus={false}
          onPress={() => { if (!disabled) { haptic.tap(); setOpen(true); } }} />} />
      <CalendarModal visible={open} iso={displayToIso(text)} onDismiss={() => setOpen(false)} onPick={pick} />
    </View>
  );
}

function CalendarModal({ visible, iso, onDismiss, onPick }: {
  visible: boolean; iso: string | null; onDismiss: () => void; onPick: (iso: string) => void;
}) {
  const t = useAppTheme();
  const today = new Date();
  const sel = iso ? new Date(iso + 'T00:00:00') : null;
  const [view, setView] = useState({ y: (sel ?? today).getFullYear(), m: (sel ?? today).getMonth() });

  // Re-centre on the selected month each time the picker opens.
  useEffect(() => {
    if (visible) { const base = sel ?? today; setView({ y: base.getFullYear(), m: base.getMonth() }); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible]);

  const grid = useMemo(() => {
    const first = new Date(view.y, view.m, 1).getDay();           // 0=Sun
    const days = new Date(view.y, view.m + 1, 0).getDate();
    const cells: (number | null)[] = Array(first).fill(null);
    for (let d = 1; d <= days; d++) cells.push(d);
    while (cells.length % 7 !== 0) cells.push(null);
    return cells;
  }, [view]);

  const step = (months: number) => {
    const d = new Date(view.y, view.m + months, 1);
    setView({ y: d.getFullYear(), m: d.getMonth() });
  };
  const isToday = (d: number) => today.getFullYear() === view.y && today.getMonth() === view.m && today.getDate() === d;
  const isSel = (d: number) => !!sel && sel.getFullYear() === view.y && sel.getMonth() === view.m && sel.getDate() === d;

  const navBtn = (icon: string, onPress: () => void, label: string) => (
    <Pressable accessibilityRole="button" accessibilityLabel={label} hitSlop={6} onPress={() => { haptic.tap(); onPress(); }}
      android_ripple={{ color: t.colors.surfaceVariant, borderless: true, radius: 20 }}
      style={{ width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' }}>
      <Icon name={icon as never} size={22} color={t.colors.onSurface} />
    </Pressable>
  );

  return (
    <TopLayer visible={visible} onDismiss={onDismiss}>
      <Pressable style={{ flex: 1, backgroundColor: t.colors.backdrop, justifyContent: 'center', padding: space.lg }} onPress={onDismiss}>
        <Pressable onPress={() => {}} style={{ backgroundColor: t.colors.elevation.level2, borderRadius: radius.xxl, padding: space.lg,
          borderWidth: 1, borderColor: t.custom.cardBorder }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: space.md }}>
            {navBtn('chevron-double-left', () => step(-12), 'Previous year')}
            {navBtn('chevron-left', () => step(-1), 'Previous month')}
            <Text variant="titleMedium" style={{ fontWeight: '700', color: t.colors.onSurface }}>{MONTHS[view.m]} {view.y}</Text>
            {navBtn('chevron-right', () => step(1), 'Next month')}
            {navBtn('chevron-double-right', () => step(12), 'Next year')}
          </View>
          <View style={{ flexDirection: 'row', marginBottom: 4 }}>
            {WEEKDAYS.map((w) => (
              <Text key={w} variant="labelSmall" style={{ flex: 1, textAlign: 'center', color: t.colors.onSurfaceVariant, fontWeight: '700' }}>{w}</Text>
            ))}
          </View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap' }}>
            {grid.map((d, i) => (
              <View key={i} style={{ width: `${100 / 7}%`, aspectRatio: 1, padding: 2 }}>
                {d ? (
                  <Pressable accessibilityRole="button" accessibilityLabel={`${d} ${MONTHS[view.m]} ${view.y}`}
                    onPress={() => onPick(`${view.y}-${pad(view.m + 1)}-${pad(d)}`)}
                    style={{ flex: 1, borderRadius: radius.lg, alignItems: 'center', justifyContent: 'center',
                      backgroundColor: isSel(d) ? t.colors.primary : isToday(d) ? t.colors.secondaryContainer : 'transparent' }}>
                    <Text variant="bodyMedium" style={{ fontWeight: isSel(d) || isToday(d) ? '700' : '400',
                      color: isSel(d) ? t.colors.onPrimary : isToday(d) ? t.colors.onSecondaryContainer : t.colors.onSurface }}>{d}</Text>
                  </Pressable>
                ) : null}
              </View>
            ))}
          </View>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: space.sm }}>
            <Pressable onPress={() => { haptic.tap(); onPick(`${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`); }} hitSlop={6}>
              <Text variant="labelLarge" style={{ color: t.colors.primary, fontWeight: '700' }}>Today</Text>
            </Pressable>
            <Pressable onPress={onDismiss} hitSlop={6}>
              <Text variant="labelLarge" style={{ color: t.colors.onSurfaceVariant, fontWeight: '700' }}>Close</Text>
            </Pressable>
          </View>
        </Pressable>
      </Pressable>
    </TopLayer>
  );
}
