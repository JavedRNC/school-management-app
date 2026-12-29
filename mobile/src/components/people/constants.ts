import type { Area, Level, Role } from '@/lib/types';

export const AREAS: { key: Area; label: string; desc: string }[] = [
  { key: 'insights', label: 'Dashboard & analytics', desc: 'School insights and reports' },
  { key: 'people', label: 'Students, teachers & parents', desc: 'Accounts, profiles, passwords' },
  { key: 'classes', label: 'Classes, subjects & timetable', desc: 'Setup, subject teachers, periods' },
  { key: 'attendance', label: 'Attendance', desc: 'Daily attendance registers' },
  { key: 'exams', label: 'Exams & marks', desc: 'Exams and marks entry' },
  { key: 'notices', label: 'Notices, banners & polls', desc: 'Announcements, homework, banners, consent forms' },
  { key: 'calendar', label: 'School calendar', desc: 'Holidays and events' },
  { key: 'leaves', label: 'Leave requests', desc: 'Approve staff and student leave' },
  { key: 'staff_attendance', label: 'Staff attendance', desc: 'Check-in board and reports' },
  { key: 'transport', label: 'Transport', desc: 'Vehicles, routes and riders' },
  { key: 'fees', label: 'Fees', desc: 'Dues, payments, receipts and UPI checks' },
  { key: 'payroll', label: 'Staff payroll & payslips', desc: 'Salaries, monthly pay runs and payslips' },
  { key: 'settings', label: 'Settings, privacy & plan', desc: 'School settings, archive, audit' },
];

export const DEFAULT_PERMS: Record<'vice_principal' | 'coordinator' | 'accountant', Record<Area, Level>> = {
  vice_principal: { insights: 'view', people: 'edit', classes: 'edit', attendance: 'edit', exams: 'edit', notices: 'edit', calendar: 'edit', settings: 'view', leaves: 'edit', staff_attendance: 'view', transport: 'edit', fees: 'view', payroll: 'none' },
  coordinator: { insights: 'view', people: 'view', classes: 'view', attendance: 'edit', exams: 'edit', notices: 'edit', calendar: 'view', settings: 'none', leaves: 'view', staff_attendance: 'none', transport: 'view', fees: 'none', payroll: 'none' },
  accountant: { insights: 'none', people: 'none', classes: 'none', attendance: 'none', exams: 'none', notices: 'none', calendar: 'none', settings: 'none', leaves: 'none', staff_attendance: 'none', transport: 'none', fees: 'edit', payroll: 'edit' },
};

/** The accountant is a finance role: only these areas are shown and granted. */
export const ACCOUNTANT_AREAS: Area[] = ['fees', 'payroll'];

export type PersonRole = 'student' | 'teacher' | 'parent' | 'vice_principal' | 'coordinator' | 'accountant';

export const LOGIN_HINT: Record<PersonRole | 'principal', { label: string; placeholder: string; numeric?: boolean }> = {
  student: { label: 'Admission no. (login ID)', placeholder: 'e.g. 2026025' },
  teacher: { label: 'Employee code (login ID)', placeholder: 'e.g. T006' },
  parent: { label: 'Mobile number (login ID)', placeholder: '10-digit mobile', numeric: true },
  vice_principal: { label: 'Login ID', placeholder: 'e.g. vp2' },
  coordinator: { label: 'Login ID', placeholder: 'e.g. coord2' },
  accountant: { label: 'Login ID', placeholder: 'e.g. accounts' },
  principal: { label: 'Login ID', placeholder: 'principal' },
};

const CHARS = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789';

/** Random 8-char temporary password with at least one letter and one digit. */
export function genPassword(): string {
  for (;;) {
    let s = '';
    for (let i = 0; i < 8; i++) s += CHARS[Math.floor(Math.random() * CHARS.length)];
    if (/[0-9]/.test(s) && /[a-zA-Z]/.test(s)) return s;
  }
}

export const isDate = (s: string) => !s || /^\d{4}-\d{2}-\d{2}$/.test(s);
export const BLOOD = ['A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-'];
export const RELATIONS = ['Father', 'Mother', 'Guardian'];

export function isStaffRole(r: Role) {
  return r === 'vice_principal' || r === 'coordinator' || r === 'accountant';
}
