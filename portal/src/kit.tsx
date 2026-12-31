// Interactive building blocks shared by the management screens: tabs, switches, side drawers, confirmations,
// chips, avatars, animated numbers and the "run an action with feedback" helper.
import { createContext, useCallback, useContext, useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react';
import { Button, Icon, Modal, useLayer, useToast } from './ui';
import { api, API_URL, ApiError } from './api';
import { MAX_PHOTO_BYTES, photoWarnings, TOO_BIG, type PhotoSpec } from './photo';

// ---------------------------------------------------------------- run an action: busy state + toast on success/failure
export function useAct() {
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const act = useCallback(async <T,>(key: string, fn: () => Promise<T>, ok?: string | ((r: T) => string)): Promise<T | undefined> => {
    setBusy(key);
    try {
      const r = await fn();
      if (ok) toast(typeof ok === 'function' ? ok(r) : ok);
      return r;
    } catch (e) {
      toast((e as Error).message, true);
      return undefined;
    } finally {
      if (alive.current) setBusy(null);
    }
  }, [toast]);
  return { busy, act };
}

// ---------------------------------------------------------------- confirmation dialog (promise based)
type Ask = { title: string; body?: ReactNode; confirm?: string; danger?: boolean };
const ConfirmCtx = createContext<(a: Ask) => Promise<boolean>>(async () => false);
export const useConfirm = () => useContext(ConfirmCtx);
export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [ask, setAsk] = useState<(Ask & { done: (v: boolean) => void }) | null>(null);
  const confirm = useCallback((a: Ask) => new Promise<boolean>((done) => setAsk({ ...a, done })), []);
  const close = (v: boolean) => { ask?.done(v); setAsk(null); };
  return (
    <ConfirmCtx.Provider value={confirm}>
      {children}
      {ask ? (
        <Modal title={ask.title} onClose={() => close(false)}
          actions={<><Button onClick={() => close(false)}>Cancel</Button><Button kind={ask.danger ? 'danger' : 'primary'} onClick={() => close(true)}>{ask.confirm ?? 'Confirm'}</Button></>}>
          {ask.body ? (typeof ask.body === 'string' ? <div className="muted">{ask.body}</div> : ask.body) : null}
        </Modal>
      ) : null}
    </ConfirmCtx.Provider>
  );
}

// ---------------------------------------------------------------- tabs (arrow keys move between tabs)
export function Tabs<T extends string>({ value, onChange, tabs, label }: { value: T; onChange: (v: T) => void; tabs: { id: T; label: string; count?: number }[]; label: string }) {
  const box = useRef<HTMLDivElement>(null);
  const onKey = (e: React.KeyboardEvent) => {
    const i = tabs.findIndex((t) => t.id === value);
    const to = e.key === 'ArrowRight' ? (i + 1) % tabs.length : e.key === 'ArrowLeft' ? (i - 1 + tabs.length) % tabs.length : e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : -1;
    if (to < 0) return;
    e.preventDefault();
    onChange(tabs[to].id);
    box.current?.querySelectorAll<HTMLElement>('[role=tab]')[to]?.focus();     // focus follows the selection
  };
  return (
    <div className="tabs" role="tablist" aria-label={label} onKeyDown={onKey} ref={box}>
      {tabs.map((t) => (
        <button key={t.id} type="button" role="tab" aria-selected={t.id === value} tabIndex={t.id === value ? 0 : -1} onClick={() => onChange(t.id)}>
          {t.label}{t.count ? <span className="count">{t.count}</span> : null}
        </button>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- switch
export function Switch({ checked, onChange, label, hint, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; hint?: string; disabled?: boolean }) {
  const id = useId();
  return (
    <div className="switchrow">
      <div className="grow"><label htmlFor={id}><b>{label}</b></label>{hint ? <p className="small muted">{hint}</p> : null}</div>
      <button id={id} type="button" role="switch" aria-checked={checked} className="switch" disabled={disabled} onClick={() => onChange(!checked)}><i /></button>
    </div>
  );
}

// ---------------------------------------------------------------- drawer: a side panel for add/edit forms (full screen on phones)
export function Drawer({ title, sub, onClose, children, footer, wide }: { title: string; sub?: string; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const id = useId();
  useLayer(ref, onClose, true);
  return (
    <div className="drawer-back" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <aside className={`drawer ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-labelledby={id} ref={ref} tabIndex={-1}>
        <header><div className="grow"><h2 id={id}>{title}</h2>{sub ? <p className="small muted">{sub}</p> : null}</div>
          <button type="button" className="iconbtn" onClick={onClose} aria-label="Close"><Icon name="close" /></button></header>
        <div className="drawer-body">{children}</div>
        {footer ? <footer>{footer}</footer> : null}
      </aside>
    </div>
  );
}

// ---------------------------------------------------------------- small pieces
const HUES = [222, 262, 12, 152, 32, 192, 322, 92];
export function Avatar({ name, size = 36, photoUrl }: { name: string; size?: number; photoUrl?: string }) {
  const initials = name.replace(/^(Mr|Mrs|Ms|Dr|Shri|Smt)\.?\s+/i, '').split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? '').join('');
  let h = 0;
  for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) % 997;
  if (photoUrl) {
    const src = photoUrl.startsWith('/') ? `${API_URL}${photoUrl}` : photoUrl;
    return <img className="avatar" src={src} alt="" aria-hidden="true" style={{ width: size, height: size, objectFit: 'cover' }} />;
  }
  return <span className="avatar" aria-hidden="true" style={{ width: size, height: size, fontSize: size * 0.38, background: `hsl(${HUES[h % HUES.length]} 55% 42%)` }}>{initials || '?'}</span>;
}

export function Chips<T extends string | number>({ options, value, onChange, label }: { options: { id: T; label: string }[]; value: T[]; onChange: (v: T[]) => void; label: string }) {
  const toggle = (id: T) => onChange(value.includes(id) ? value.filter((x) => x !== id) : [...value, id]);
  return (
    <div className="field"><span>{label}</span>
      <div className="chips" role="group" aria-label={label}>
        {options.map((o) => <button key={String(o.id)} type="button" className="chip" aria-pressed={value.includes(o.id)} onClick={() => toggle(o.id)}>{o.label}</button>)}
      </div>
    </div>
  );
}

export function TextArea({ label, value, onChange, hint, error, ...rest }: { label: string; value: string; onChange: (v: string) => void; hint?: string; error?: string | null }
  & Omit<React.TextareaHTMLAttributes<HTMLTextAreaElement>, 'onChange' | 'value'>) {
  const id = useId();
  return (
    <div className="field"><label htmlFor={id}><span>{label}</span></label>
      <textarea id={id} className="input" value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={error ? true : undefined} {...rest} />
      {error ? <span className="err" role="alert">{error}</span> : hint ? <small>{hint}</small> : null}
    </div>
  );
}

/** What the server answers for an uploaded photo: the copy to show (url), for banners also the filled copy. */
export type Uploaded = { url: string; fill_url?: string; width?: number; height?: number };

async function photoSize(file: File): Promise<[number, number]> {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();                      // the browser applies the camera's rotation, like the server does
    return [img.naturalWidth, img.naturalHeight];
  } catch {
    return [0, 0];                           // unreadable here: the server still checks it
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Upload a photo for a banner, profile, logo, etc. Photos up to 10 MB go up at full quality; the server keeps the
 * photo as taken and makes a sharp copy for the screen. If the photo's shape or size won't fit its spot, the person
 * is told what will happen (cut off, blurred edges, blurry) and chooses Cancel or Upload anyway. */
export function ImageUpload({ kind, value, onChange, onUploaded, label = 'Picture (optional)' }:
  { kind: string; value: string; onChange: (url: string) => void; onUploaded?: (r: Uploaded) => void; label?: string }) {
  const ref = useRef<HTMLInputElement>(null);
  const toast = useToast();
  const confirm = useConfirm();
  const [busy, setBusy] = useState(false);
  const [hint, setHint] = useState('');
  const [spec, setSpec] = useState<PhotoSpec | null>(null);
  useEffect(() => {
    let on = true;
    api<{ recommended: string } & PhotoSpec>('/uploads/hint', { query: { kind } })
      .then((r) => { if (on) { setHint(r.recommended); setSpec(r.width ? r : null); } })
      .catch(() => { /* hint is optional */ });
    return () => { on = false; };
  }, [kind]);
  async function pick(file: File | undefined) {
    if (ref.current) ref.current.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) { toast('Choose an image file (JPG, PNG or WebP).', true); return; }
    if (file.size > MAX_PHOTO_BYTES) { toast(TOO_BIG, true); return; }
    const [w, h] = await photoSize(file);
    const warn = photoWarnings(w, h, spec);
    if (warn.length && !(await confirm({ title: 'Check this photo', confirm: 'Upload anyway',
      body: <div className="stack">{warn.map((m) => <p key={m} className="muted">{m}</p>)}</div> }))) return;
    const form = new FormData();
    form.append('kind', kind);
    form.append('file', file);
    setBusy(true);
    try {
      const r = await api<Uploaded>('/uploads/image', { form });
      onChange(r.url);
      onUploaded?.(r);
      toast('Photo added and auto-fitted to size.');
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Could not upload that photo.', true);
    } finally {
      setBusy(false);
    }
  }
  const src = value ? (value.startsWith('/') ? `${API_URL}${value}` : value) : '';
  return (
    <div className="field">
      <label><span>{label}</span></label>
      {src && kind !== 'banner' ? <img src={src} alt="Current picture" className="img-preview" /> : null}
      <div className="row">
        <input ref={ref} type="file" accept="image/*" hidden onChange={(e) => pick(e.target.files?.[0])} />
        <Button type="button" busy={busy} onClick={() => ref.current?.click()}>{src ? 'Change photo' : 'Upload photo'}</Button>
        {src ? <Button type="button" onClick={() => onChange('')}>Remove</Button> : null}
      </div>
      {hint ? <small>{hint}</small> : null}
    </div>
  );
}

/** A number that counts up to its value the first time it appears (skipped when the user prefers less motion). */
export function CountUp({ value, format = (n: number) => new Intl.NumberFormat('en-IN').format(Math.round(n)) }: { value: number; format?: (n: number) => string }) {
  const [shown, setShown] = useState(value);
  const from = useRef(0);
  useEffect(() => {
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches || Math.abs(value - from.current) < 2) { setShown(value); from.current = value; return; }
    const start = performance.now(), a = from.current, d = 600;
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - start) / d);
      setShown(a + (value - a) * (1 - Math.pow(1 - p, 3)));
      if (p < 1) raf = requestAnimationFrame(tick); else from.current = value;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return <span className="num">{format(shown)}</span>;
}

export function RowActions({ children }: { children: ReactNode }) {
  return <div className="rowactions" onClick={(e) => e.stopPropagation()}>{children}</div>;
}
export function IconButton({ icon, label, onClick, danger, disabled }: { icon: string; label: string; onClick: () => void; danger?: boolean; disabled?: boolean }) {
  return <button type="button" className={`iconbtn ${danger ? 'danger' : ''}`} onClick={onClick} aria-label={label} title={label} disabled={disabled}><Icon name={icon} /></button>;
}

/** Client-side search over a list. */
export function useFilter<T>(rows: T[] | null | undefined, q: string, text: (r: T) => string) {
  return useMemo(() => {
    const s = q.trim().toLowerCase();
    return (rows ?? []).filter((r) => !s || text(r).toLowerCase().includes(s));
  }, [rows, q, text]);
}

/** A typed amount or count as a number, or null when it is empty or not a proper number ("1.2.3", "."). */
export function num(v: string): number | null {
  return /^\d+(\.\d+)?$/.test(v.trim()) ? Number(v) : null;
}

/** Print one part of the page (a receipt) on its own: a copy is placed beside the app, and the app is hidden while printing. */
export function printNode(el: HTMLElement | null) {
  if (!el) return;
  const holder = document.createElement('div');
  holder.id = 'print-root';
  holder.appendChild(el.cloneNode(true));
  document.body.appendChild(holder);
  document.body.classList.add('printing');
  let timer = 0;
  const done = () => { window.clearTimeout(timer); document.body.classList.remove('printing'); holder.remove(); window.removeEventListener('afterprint', done); };
  window.addEventListener('afterprint', done);
  timer = window.setTimeout(done, 60000);       // browsers that never fire afterprint
  window.print();
}

export const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
export const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
export const dayLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
