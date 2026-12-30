import { useEffect, useState } from 'react';
import { api } from '../api';
import { Avatar, dayLabel, Tabs, today, useAct } from '../kit';
import { Badge, Button, Empty, ErrorBox, Loading, PageHead, parseTime, Select, Text, useLoad, useToast } from '../ui';
import { ReadOnlyNote, ROLE_LABEL, useSchool } from './ctx';

type DayRow = { user_id: number; name: string; role: string; login_id: string; status: string; check_in_at?: string | null; check_out_at?: string | null; manual?: boolean; note?: string };
type Day = { date: string; is_school_day: boolean; reason: string; rows: DayRow[]; summary: { present: number; late: number; leave: number; absent: number } };
type Report = { month: string; school_days: number; rows: { user_id: number; name: string; role: string; present: number; late: number; leave: number; absent: number; percent: number }[] };
type Geo = { lat: number | null; lng: number | null; radius_m: number; late_after: string; configured: boolean; biometric_enabled?: boolean };
const clock = (s: string) => parseTime(s)?.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }) ?? '';
const TONE: Record<string, string> = { present: 'active', late: 'trial', leave: 'free', absent: 'expired' };

export function Staff() {
  const { school } = useSchool();
  const canWrite = school?.can_write !== false;
  const [tab, setTab] = useState<'day' | 'month' | 'setup'>('day');
  // Biometric attendance is switched off on some servers (production for now): then the tab is only about the location.
  const geo = useLoad(() => api<Geo>('/staff-attendance/settings'), []);
  const bio = geo.data?.biometric_enabled === true;
  return (
    <>
      <PageHead title="Staff attendance" sub="Staff check in from the app when they are inside the school. You can also mark someone by hand." />
      <ReadOnlyNote />
      <Tabs label="Section" value={tab} onChange={setTab} tabs={[{ id: 'day', label: 'Day' }, { id: 'month', label: 'Monthly report' }, { id: 'setup', label: bio ? 'Location & biometric' : 'Location' }]} />
      {tab === 'day' ? <DayView canWrite={canWrite} /> : tab === 'month' ? <Month /> : <Setup canWrite={canWrite} biometric={bio} />}
    </>
  );
}

function DayView({ canWrite }: { canWrite: boolean }) {
  const [day, setDay] = useState(today());
  const d = useLoad(() => api<Day>('/staff-attendance/day', { query: { day } }), [day], true);
  const { act, busy } = useAct();
  const mark = async (r: DayRow, present: boolean) => {
    if (!d.data || d.data.date !== day) return;
    if (await act(`m${r.user_id}`, () => api('/staff-attendance/manual', { body: { user_id: r.user_id, date: day, present, note: 'Marked from the portal' } }), `${r.name} marked ${present ? 'present' : 'absent'}`)) d.reload();
  };
  const x = d.data;
  return (
    <>
      <div className="toolbar"><Text label="Day" type="date" value={day} onChange={(v) => v && setDay(v)} max={today()} /></div>
      {d.error ? <ErrorBox message={d.error} onRetry={d.reload} /> : !x ? <Loading rows={6} /> : (
        <section className="card flush">
          <div className="spread" style={{ padding: '14px 18px' }}><h2>{dayLabel(x.date)}</h2>
            <div className="row"><Badge status="active">{x.summary.present} present</Badge><Badge status="trial">{x.summary.late} late</Badge><Badge status="free">{x.summary.leave} on leave</Badge><Badge status="expired">{x.summary.absent} absent</Badge></div></div>
          {!x.is_school_day ? <div className="alert warn" style={{ margin: '0 18px 14px' }}>Not a school day{x.reason ? ` (${x.reason})` : ''}.</div> : null}
          {!x.rows.length ? <Empty title="No staff accounts yet" /> : <div className="list">{x.rows.map((r) => (
            <div key={r.user_id} className="item"><div className="person grow"><Avatar name={r.name} /><div><b>{r.name}</b><small>{ROLE_LABEL[r.role] ?? r.role} · {r.login_id}{r.check_in_at ? ` · in ${clock(r.check_in_at)}` : ''}{r.check_out_at ? ` · out ${clock(r.check_out_at)}` : ''}{r.manual ? ' · marked by hand' : ''}</small>{r.note && r.note.includes('⚠') ? <small className="warn-text" role="note">{r.note}</small> : null}</div></div>
              <Badge status={TONE[r.status]}>{r.status}</Badge>
              {canWrite && r.status !== 'leave' ? (r.status === 'absent'
                ? <Button kind="small" busy={busy === `m${r.user_id}`} onClick={() => mark(r, true)} aria-label={`Mark ${r.name} present`}>Mark present</Button>
                : <Button kind="small" busy={busy === `m${r.user_id}`} onClick={() => mark(r, false)} aria-label={`Mark ${r.name} absent`}>Mark absent</Button>) : null}
            </div>
          ))}</div>}
        </section>
      )}
    </>
  );
}

function Month() {
  const [month, setMonth] = useState(today().slice(0, 7));
  const r = useLoad(() => api<Report>('/staff-attendance/report', { query: { month } }), [month]);
  return (
    <>
      <div className="toolbar"><Text label="Month" type="month" value={month} onChange={(v) => v && setMonth(v)} max={today().slice(0, 7)} /></div>
      {r.error ? <ErrorBox message={r.error} onRetry={r.reload} /> : !r.data ? <Loading rows={6} /> : !r.data.rows.length ? <div className="card"><Empty title="No staff accounts yet" /></div> : (
        <section className="card flush"><p className="muted small" style={{ padding: '14px 18px 4px' }}>{r.data.school_days} school days so far this month</p>
          <div className="tablewrap"><table className="t"><thead><tr><th>Staff member</th><th className="right">Present</th><th className="right">Late</th><th className="right">Leave</th><th className="right">Absent</th><th style={{ width: 180 }}>Attendance</th></tr></thead>
            <tbody>{r.data.rows.map((x) => (
              <tr key={x.user_id}><td className="primary-cell"><b>{x.name}</b><small>{ROLE_LABEL[x.role] ?? x.role}</small></td><td data-label="Present" className="right num">{x.present}</td><td data-label="Late" className="right num">{x.late}</td>
                <td data-label="Leave" className="right num">{x.leave}</td><td data-label="Absent" className="right num">{x.absent}</td>
                <td data-label="Attendance"><div className="row" style={{ flexWrap: 'nowrap' }}><div className={`meter grow ${x.percent < 60 ? 'low' : x.percent < 80 ? 'mid' : 'high'}`}><i style={{ width: `${x.percent}%` }} /></div><span className="num small">{x.percent}%</span></div></td></tr>
            ))}</tbody></table></div></section>
      )}
    </>
  );
}

function Setup({ canWrite, biometric }: { canWrite: boolean; biometric: boolean }) {
  const g = useLoad(() => api<Geo>('/staff-attendance/settings'), []);
  const toast = useToast();
  const { act, busy } = useAct();
  const [lat, setLat] = useState(''); const [lng, setLng] = useState(''); const [radius, setRadius] = useState('150'); const [late, setLate] = useState('08:45'); const [finding, setFinding] = useState(false);
  useEffect(() => { if (g.data) { setLat(g.data.lat === null ? '' : String(g.data.lat)); setLng(g.data.lng === null ? '' : String(g.data.lng)); setRadius(String(g.data.radius_m)); setLate(g.data.late_after); } }, [g.data]);
  if (g.error) return <ErrorBox message={g.error} onRetry={g.reload} />;
  if (!g.data) return <Loading />;
  const here = () => {
    if (!navigator.geolocation) { toast('This browser cannot find your location. Type the numbers instead.', true); return; }
    setFinding(true);
    navigator.geolocation.getCurrentPosition((p) => { setLat(p.coords.latitude.toFixed(6)); setLng(p.coords.longitude.toFixed(6)); setFinding(false); toast(`Location found, accurate to about ${Math.round(p.coords.accuracy)} m`); },
      () => { setFinding(false); toast('Location was not allowed. Type the numbers instead.', true); }, { enableHighAccuracy: true, timeout: 15000 });
  };
  const la = Number(lat), lo = Number(lng), ra = Number(radius);
  const bad = lat === '' || lng === '' || Number.isNaN(la) || Number.isNaN(lo) || Math.abs(la) > 90 || Math.abs(lo) > 180 ? 'Enter a valid latitude (−90 to 90) and longitude (−180 to 180)' : !(ra >= 5 && ra <= 1000) ? 'Distance must be 5 to 1000 metres' : !/^\d\d:\d\d$/.test(late) ? 'Set the late time' : null;
  const save = async (e: React.FormEvent) => { e.preventDefault(); if (bad) return; const r = await act('save', () => api<Geo>('/staff-attendance/settings', { method: 'PUT', body: { lat: la, lng: lo, radius_m: ra, late_after: late } }), 'School location saved'); if (r) g.setData(r); };
  return (
    <div className="stack">
    <form className="card stack" style={{ maxWidth: 620 }} onSubmit={save} noValidate>
      <h2>Where is the school?</h2>
      <p className="muted small">Staff can check in only when their phone is within this distance of the school. Open this page on a device that is at the school and use "Use my location", or copy the numbers from a maps app.</p>
      {!g.data.configured ? <div className="alert warn">The location is not set yet, so staff cannot check in from the app.</div> : null}
      <div className="cols"><Text label="Latitude" value={lat} onChange={setLat} inputMode="decimal" disabled={!canWrite} placeholder="23.344100" /><Text label="Longitude" value={lng} onChange={setLng} inputMode="decimal" disabled={!canWrite} placeholder="85.309600" />
        <Text label="Allowed distance (metres)" value={radius} onChange={(v) => setRadius(v.replace(/\D/g, '').slice(0, 4))} inputMode="numeric" disabled={!canWrite} /><Text label="Late after" type="time" value={late} onChange={setLate} disabled={!canWrite} /></div>
      {bad && (lat || lng) ? <div className="alert bad" role="alert">{bad}</div> : null}
      {canWrite ? <div className="row"><Button icon="pin" busy={finding} onClick={here}>Use my location</Button><Button kind="primary" type="submit" busy={busy === 'save'} disabled={!!bad}>Save location</Button>
        {lat && lng && !bad ? <a className="btn" href={`https://www.openstreetmap.org/?mlat=${la}&mlon=${lo}#map=17/${la}/${lo}`} target="_blank" rel="noreferrer noopener">Check on a map</a> : null}</div> : null}
    </form>
    {biometric ? <Biometric canWrite={canWrite} /> : null}
    </div>
  );
}

type Device = { id: number; label: string; platform: string; status: string; staff?: string; key_alg?: string; last_used_at?: string | null };
type Station = { id: number; label: string; active: boolean; last_seen_at?: string | null };
type Enrolment = { user_id: number; staff: string; last_used_at?: string | null };
const SOURCES: [string, string][] = [['off', 'Off'], ['phone', 'Phone — face / fingerprint + location'], ['scanner', 'Biometric station at the office']];

function Biometric({ canWrite }: { canWrite: boolean }) {
  const s = useLoad(() => api<{ source: string }>('/biometric/settings'), []);
  const devs = useLoad(() => api<Device[]>('/biometric/devices'), []);
  const { act, busy } = useAct();
  const source = s.data?.source ?? 'off';
  const setSource = async (v: string) => {
    const r = await act('src', () => api<{ source: string }>('/biometric/settings', { method: 'PUT', body: { source: v } }),
      v === 'off' ? 'Biometric attendance turned off' : v === 'phone' ? 'Staff will confirm attendance with their phone' : 'Attendance will be taken at the office station');
    if (r) { s.setData(r); devs.reload(); }
  };
  const approve = async (d: Device) => { if (await act(`a${d.id}`, () => api(`/biometric/devices/${d.id}/approve`, { method: 'POST' }), `${d.staff}'s device approved`)) devs.reload(); };
  const revoke = async (d: Device) => { if (await act(`r${d.id}`, () => api(`/biometric/devices/${d.id}/revoke`, { method: 'POST' }), `${d.staff}'s device removed`)) devs.reload(); };
  const pending = (devs.data ?? []).filter((d) => d.status === 'pending');
  const active = (devs.data ?? []).filter((d) => d.status === 'active');
  // scanner mode
  const stations = useLoad(() => (source === 'scanner' ? api<Station[]>('/biometric/stations') : Promise.resolve([] as Station[])), [source]);
  const enrols = useLoad(() => (source === 'scanner' ? api<Enrolment[]>('/biometric/enrolments') : Promise.resolve([] as Enrolment[])), [source]);
  const [newKey, setNewKey] = useState<string | null>(null);
  const addStation = async () => { const r = await act('addst', () => api<{ key: string }>('/biometric/stations', { method: 'POST', body: { label: 'Office station' } }), 'Station added — copy its key now'); if (r) { setNewKey(r.key); stations.reload(); } };
  const revokeStation = async (st: Station) => { if (await act(`st${st.id}`, () => api(`/biometric/stations/${st.id}/revoke`, { method: 'POST' }), 'Station removed')) stations.reload(); };
  const removeEnrol = async (e: Enrolment) => { if (await act(`en${e.user_id}`, () => api(`/biometric/enrolments/${e.user_id}/remove`, { method: 'POST' }), `${e.staff} removed`)) enrols.reload(); };
  return (
    <section className="card stack" style={{ maxWidth: 620 }} aria-labelledby="bio-h">
      <h2 id="bio-h">Biometric attendance</h2>
      <p className="muted small">Choose how staff confirm it is really them when they mark attendance. On <b>Phone</b>, each staff member registers one phone (face/fingerprint) and you approve it below. The <b>station</b> option (a shared scanner at the office) is coming soon.</p>
      <Select label="Source" value={source} onChange={setSource} disabled={!canWrite || busy === 'src'}
        options={SOURCES.map(([v, l]): [string, string] => [v, l])} />
      {source === 'phone' ? (
        devs.error ? <ErrorBox message={devs.error} onRetry={devs.reload} /> : !devs.data ? <Loading rows={2} /> : (
          <div className="stack">
            <h3>Staff devices</h3>
            {!pending.length && !active.length ? <Empty title="No devices yet">When a staff member sets up biometric attendance in the app, their phone will appear here for you to approve.</Empty> : null}
            {pending.length ? <div className="list" aria-label="Awaiting approval">{pending.map((d) => (
              <div key={d.id} className="item"><div className="grow"><b>{d.staff}</b><small>{d.platform || 'phone'}{d.label ? ` · ${d.label}` : ''} · waiting for approval</small></div>
                <Badge status="trial">pending</Badge>
                {canWrite ? <><Button kind="small" busy={busy === `a${d.id}`} onClick={() => approve(d)} data-testid="approve-device">Approve</Button>
                  <Button kind="small" busy={busy === `r${d.id}`} onClick={() => revoke(d)}>Reject</Button></> : null}</div>
            ))}</div> : null}
            {active.length ? <div className="list" aria-label="Approved">{active.map((d) => (
              <div key={d.id} className="item"><div className="person grow"><Avatar name={d.staff || ''} /><div><b>{d.staff}</b><small>{d.platform || 'phone'}{d.label ? ` · ${d.label}` : ''}{d.last_used_at ? ` · last used ${dayLabel(d.last_used_at)}` : ''}</small></div></div>
                <Badge status="active">approved</Badge>
                {canWrite ? <Button kind="small" busy={busy === `r${d.id}`} onClick={() => revoke(d)} aria-label={`Remove ${d.staff}'s device`}>Remove</Button> : null}</div>
            ))}</div> : null}
          </div>
        )
      ) : null}
      {source === 'scanner' ? (
        <div className="stack">
          {newKey ? <div className="alert warn" role="alert"><div className="grow"><b>Copy this station key now — it is shown only once.</b><br /><code style={{ wordBreak: 'break-all' }}>{newKey}</code><br /><small>Paste it into the station app at the office. If you lose it, remove the station and add a new one.</small></div><Button kind="small" onClick={() => setNewKey(null)}>Done</Button></div> : null}
          <div className="spread"><h3>Stations</h3>{canWrite ? <Button kind="small" icon="plus" busy={busy === 'addst'} onClick={addStation}>Add station</Button> : null}</div>
          {stations.error ? <ErrorBox message={stations.error} onRetry={stations.reload} /> : !stations.data ? <Loading rows={1} /> : !stations.data.length ? <Empty title="No stations yet">Add a station, then paste its key into the scanner app at the office.</Empty> : (
            <div className="list" aria-label="Stations">{stations.data.map((st) => (
              <div key={st.id} className="item"><div className="grow"><b>{st.label || 'Station'}</b><small>{st.last_seen_at ? `last seen ${dayLabel(st.last_seen_at)}` : 'not connected yet'}</small></div>
                {canWrite ? <Button kind="small" busy={busy === `st${st.id}`} onClick={() => revokeStation(st)}>Remove</Button> : null}</div>
            ))}</div>
          )}
          <h3>Enrolled staff</h3>
          <p className="muted small">Staff are enrolled at the station itself (fingerprint captured there). They appear here once enrolled.</p>
          {enrols.error ? <ErrorBox message={enrols.error} onRetry={enrols.reload} /> : !enrols.data ? <Loading rows={1} /> : !enrols.data.length ? <Empty title="No one enrolled yet" /> : (
            <div className="list" aria-label="Enrolled staff">{enrols.data.map((e) => (
              <div key={e.user_id} className="item"><div className="person grow"><Avatar name={e.staff} /><div><b>{e.staff}</b><small>{e.last_used_at ? `last used ${dayLabel(e.last_used_at)}` : 'not used yet'}</small></div></div>
                {canWrite ? <Button kind="small" busy={busy === `en${e.user_id}`} onClick={() => removeEnrol(e)}>Remove</Button> : null}</div>
            ))}</div>
          )}
        </div>
      ) : null}
    </section>
  );
}
