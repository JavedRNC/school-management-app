import { useState } from 'react';
import { api } from '../api';
import { Switch, useAct, useConfirm } from '../kit';
import { Button, ErrorBox, fmtDateTime, Loading, PageHead, useLoad } from '../ui';

type Retention = {
  enabled: boolean;
  dry_run: boolean;
  windows: { notifications: number; audit_logs: number; onboarding_events: number; poll_responses: number };
  last_run: { at: string; dry_run: boolean; deleted: Record<string, number> } | null;
};
type RunResult = { dry_run: boolean; deleted: Record<string, number> };
type BackupResult = { configured: boolean; ok: boolean; schools?: { backed_up: number; pruned: number } };

const LABELS: Record<string, string> = {
  notifications: 'Notifications', audit_logs: 'Activity logs',
  onboarding_events: 'Onboarding events', poll_responses: 'Poll responses',
};
const counts = (d: Record<string, number>) => Object.entries(d).map(([k, v]) => `${LABELS[k] ?? k} ${v}`).join(', ');

/** Platform → Maintenance: data-cleanup switches + manual "run now", and a manual full-database backup.
 *  Records (fees, marks, attendance, accounts) are never deleted by cleanup. */
export function Maintenance() {
  const r = useLoad(() => api<Retention>('/admin/retention'), []);
  const { act, busy } = useAct();
  const confirm = useConfirm();
  const [preview, setPreview] = useState<Record<string, number> | null>(null);
  const [ran, setRan] = useState<RunResult | null>(null);
  const [backup, setBackup] = useState<BackupResult | null>(null);

  if (r.error) return <><PageHead title="Maintenance" /><ErrorBox message={r.error} onRetry={r.reload} /></>;
  if (!r.data) return <><PageHead title="Maintenance" /><Loading rows={5} /></>;
  const d = r.data;

  async function save(enabled: boolean, dry_run: boolean) {
    const ok = await act('save', () => api('/admin/retention', { method: 'PUT', body: { enabled, dry_run } }), 'Saved');
    if (ok) r.reload();
  }
  async function runPreview() {
    const res = await act('preview', () => api<RunResult>('/admin/retention/preview', { method: 'POST' }));
    if (res) setPreview(res.deleted);
  }
  async function runNow() {
    if (!d.dry_run && !(await confirm({
      title: 'Delete old data now?', danger: true, confirm: 'Delete now',
      body: 'Report-only is off, so this permanently deletes the rows shown. Records (fees, marks, attendance) are not affected. This cannot be undone.',
    }))) return;
    const res = await act('run', () => api<RunResult>('/admin/retention/run', { method: 'POST' }),
      d.dry_run ? 'Reported — nothing deleted' : 'Cleanup finished');
    if (res) { setRan(res); r.reload(); }
  }
  async function backupNow() {
    const res = await act('backup', () => api<BackupResult>('/admin/backup/run', { method: 'POST' }), 'Backup finished');
    if (res) setBackup(res);
  }

  return (
    <>
      <PageHead title="Maintenance" sub="Clean up old data and back up the database. Records (fees, marks, attendance) are never deleted." />
      <div className="grid g21">
        <section className="card stack">
          <h2>Automatic cleanup</h2>
          <Switch label="Automatic cleanup" hint="Runs once a day and removes rows older than the windows shown."
            checked={d.enabled} disabled={busy === 'save'} onChange={(c) => save(c, d.dry_run)} />
          <Switch label="Report only (dry-run)" hint="When on, cleanup only counts what it would delete — it deletes nothing. Turn this off to let it actually delete."
            checked={d.dry_run} disabled={busy === 'save'} onChange={(c) => save(d.enabled, c)} />
          <div className={`alert ${d.enabled && !d.dry_run ? 'bad' : ''}`} role="note">
            {!d.enabled
              ? 'Daily cleanup is OFF. You can still run it manually below.'
              : d.dry_run
                ? 'Cleanup is ON but in report-only mode — nothing is being deleted yet.'
                : '⚠️ Cleanup is ON and WILL DELETE old rows on its daily run.'}
          </div>
          <div className="cols">
            <Button busy={busy === 'preview'} onClick={runPreview}>Preview what would be deleted</Button>
            <Button kind="primary" busy={busy === 'run'} onClick={runNow}>Run cleanup now</Button>
          </div>
          {preview ? <p className="small muted">Would delete: {counts(preview)}.</p> : null}
          {ran ? <p className="small">{ran.dry_run ? 'Reported (nothing deleted)' : 'Deleted'}: {counts(ran.deleted)}.</p> : null}
        </section>

        <section className="card stack">
          <h2>Database backup</h2>
          <p className="small muted">Saves per-school Excel files and a full database snapshot to the off-site store. Runs automatically every day; use this to take one right now.</p>
          <div><Button kind="primary" busy={busy === 'backup'} onClick={backupNow}>Back up the database now</Button></div>
          {backup ? (
            <p className={`small ${backup.configured ? '' : 'muted'}`}>
              {!backup.configured
                ? 'Backups aren’t configured on this server yet (off-site storage settings are missing).'
                : backup.ok
                  ? `Backup finished — ${backup.schools?.backed_up ?? 0} school file(s) saved${backup.schools?.pruned ? `, ${backup.schools.pruned} old one(s) removed` : ''}, plus a full database snapshot.`
                  : 'Backup ran but reported errors — check the server logs.'}
            </p>
          ) : null}
          <hr />
          <h2>Cleanup windows</h2>
          <dl className="dl">
            <div><dt>Notifications</dt><dd>older than {d.windows.notifications} days</dd></div>
            <div><dt>Activity logs</dt><dd>older than {d.windows.audit_logs} days</dd></div>
            <div><dt>Onboarding events</dt><dd>older than {d.windows.onboarding_events} days (resolved only)</dd></div>
            <div><dt>Poll responses</dt><dd>{d.windows.poll_responses} days after the poll is archived</dd></div>
          </dl>
          <p className="small muted">Never touched: fees, payments, receipts, marks, exams, attendance, and all school &amp; account data.</p>
          <h2>Last automatic run</h2>
          {d.last_run
            ? <p className="small">{fmtDateTime(d.last_run.at)} — {d.last_run.dry_run ? 'report only' : 'deleted'}: {counts(d.last_run.deleted)}</p>
            : <p className="small muted">Hasn’t run yet.</p>}
        </section>
      </div>
    </>
  );
}
