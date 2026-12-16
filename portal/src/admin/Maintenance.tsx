import { useState } from 'react';
import { api } from '../api';
import { Switch, useAct } from '../kit';
import { Button, ErrorBox, fmtDateTime, Loading, PageHead, useLoad } from '../ui';

type Retention = {
  enabled: boolean;
  dry_run: boolean;
  windows: { notifications: number; audit_logs: number; onboarding_events: number; poll_responses: number };
  last_run: { at: string; dry_run: boolean; deleted: Record<string, number> } | null;
};

const LABELS: Record<string, string> = {
  notifications: 'Notifications', audit_logs: 'Activity logs',
  onboarding_events: 'Onboarding events', poll_responses: 'Poll responses',
};

/** Platform → Data cleanup: turn automatic retention on/off, keep it in report-only mode, and preview the counts.
 *  Records (fees, marks, attendance, accounts) are never deleted by this job. */
export function Maintenance() {
  const r = useLoad(() => api<Retention>('/admin/retention'), []);
  const { act, busy } = useAct();
  const [preview, setPreview] = useState<Record<string, number> | null>(null);

  if (r.error) return <><PageHead title="Data cleanup" /><ErrorBox message={r.error} onRetry={r.reload} /></>;
  if (!r.data) return <><PageHead title="Data cleanup" /><Loading rows={5} /></>;
  const d = r.data;

  async function save(enabled: boolean, dry_run: boolean) {
    const ok = await act('save', () => api('/admin/retention', { method: 'PUT', body: { enabled, dry_run } }), 'Saved');
    if (ok) r.reload();
  }
  async function runPreview() {
    const res = await act('preview', () => api<{ deleted: Record<string, number> }>('/admin/retention/preview', { method: 'POST' }));
    if (res) setPreview(res.deleted);
  }

  return (
    <>
      <PageHead title="Data cleanup" sub="Automatically remove old notifications and logs. Records (fees, marks, attendance) are never deleted." />
      <div className="grid g21">
        <section className="card stack">
          <Switch label="Automatic cleanup" hint="Runs once a day and removes rows older than the windows shown here."
            checked={d.enabled} disabled={busy === 'save'} onChange={(c) => save(c, d.dry_run)} />
          <Switch label="Report only (dry-run)" hint="When on, cleanup only counts what it would delete — it deletes nothing. Turn this off to let it actually delete."
            checked={d.dry_run} disabled={busy === 'save'} onChange={(c) => save(d.enabled, c)} />
          <div className={`alert ${d.enabled && !d.dry_run ? 'bad' : ''}`} role="note">
            {!d.enabled
              ? 'Cleanup is OFF — nothing is removed.'
              : d.dry_run
                ? 'Cleanup is ON but in report-only mode — nothing is being deleted yet.'
                : '⚠️ Cleanup is ON and WILL DELETE old rows on its daily run.'}
          </div>
          <div><Button busy={busy === 'preview'} onClick={runPreview}>Preview what would be deleted now</Button></div>
          {preview ? (
            <dl className="dl">
              {Object.entries(preview).map(([k, v]) => (
                <div key={k}><dt>{LABELS[k] ?? k}</dt><dd>{v.toLocaleString()} rows</dd></div>
              ))}
            </dl>
          ) : null}
        </section>

        <section className="card stack">
          <h2>What gets cleaned</h2>
          <dl className="dl">
            <div><dt>Notifications</dt><dd>older than {d.windows.notifications} days</dd></div>
            <div><dt>Activity logs</dt><dd>older than {d.windows.audit_logs} days</dd></div>
            <div><dt>Onboarding events</dt><dd>older than {d.windows.onboarding_events} days (resolved only)</dd></div>
            <div><dt>Poll responses</dt><dd>{d.windows.poll_responses} days after the poll is archived</dd></div>
          </dl>
          <p className="small muted">Never touched: fees, payments, receipts, marks, exams, attendance, and all school &amp; account data.</p>
          <h2>Last run</h2>
          {d.last_run
            ? <p>{fmtDateTime(d.last_run.at)} — {d.last_run.dry_run ? 'report only' : 'deleted'}: {Object.entries(d.last_run.deleted).map(([k, v]) => `${LABELS[k] ?? k} ${v}`).join(', ')}</p>
            : <p className="small muted">Hasn’t run yet.</p>}
        </section>
      </div>
    </>
  );
}
