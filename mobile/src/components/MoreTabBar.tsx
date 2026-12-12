import { router } from 'expo-router';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useAuth, useCan } from '@/lib/auth';
import { haptic } from '@/lib/feedback';

import { TabBar, TabDef, TabItem } from './RoleTabs';

/**
 * The "More"/drill-down screens (banners, fees, leaves, …) open in their own stack over the role tabs, which
 * meant the bottom navigation vanished and the only way back was the top back arrow. This mirrors the role's
 * bottom bar at the foot of every More screen so navigation never disappears. It is a flex sibling of the
 * stack (not an overlay), so screen content, FABs and action bars lay out above it instead of behind it.
 *
 * Every More screen is reached from the "Me" (profile) tab, so Me is shown as the active destination; tapping
 * any tab jumps straight back out to that section.
 */
type Dest = TabDef & { route: string };

export function MoreTabBar() {
  const insets = useSafeAreaInsets();
  const { user } = useAuth();
  // Permissions for the principal/VP/coordinator bar (mirrors PrincipalLayout's visibility).
  const insights = useCan('insights', 'view');
  const people = useCan('people', 'view');
  const classes = useCan('classes', 'view');
  const notices = useCan('notices', 'view');

  const role = user?.role;
  if (!role) return null;

  let base = '';
  let defs: Dest[] = [];
  if (role === 'principal' || role === 'vice_principal' || role === 'coordinator') {
    base = 'principal';
    defs = [
      { name: 'index', title: 'Insights', icon: 'chart-box-outline', iconActive: 'chart-box', route: '/principal', visible: insights },
      { name: 'people', title: 'People', icon: 'account-group-outline', iconActive: 'account-group', route: '/principal/people', visible: people },
      { name: 'classes', title: 'Classes', icon: 'google-classroom', iconActive: 'google-classroom', route: '/principal/classes', visible: classes },
      { name: 'notices', title: 'Notices', icon: 'bullhorn-outline', iconActive: 'bullhorn', route: '/principal/notices', visible: notices },
      { name: 'profile', title: 'Me', icon: 'account-circle-outline', iconActive: 'account-circle', route: '/principal/profile' },
    ];
  } else if (role === 'teacher') {
    base = 'teacher';
    defs = [
      { name: 'index', title: 'Today', icon: 'calendar-today-outline', iconActive: 'calendar-today', route: '/teacher' },
      { name: 'attendance', title: 'Attendance', icon: 'clipboard-check-outline', iconActive: 'clipboard-check', route: '/teacher/attendance' },
      { name: 'marks', title: 'Marks', icon: 'pencil-box-multiple-outline', iconActive: 'pencil-box-multiple', route: '/teacher/marks' },
      { name: 'posts', title: 'Posts', icon: 'bullhorn-outline', iconActive: 'bullhorn', route: '/teacher/posts' },
      { name: 'profile', title: 'Me', icon: 'account-circle-outline', iconActive: 'account-circle', route: '/teacher/profile' },
    ];
  } else if (role === 'student' || role === 'parent') {
    base = role;
    defs = [
      { name: 'index', title: 'Home', icon: 'home-variant-outline', iconActive: 'home-variant', route: `/${base}` },
      { name: 'marks', title: 'Results', icon: 'trophy-outline', iconActive: 'trophy', route: `/${base}/marks` },
      { name: 'timetable', title: 'Timetable', icon: 'calendar-clock-outline', iconActive: 'calendar-clock', route: `/${base}/timetable` },
      { name: 'homework', title: 'Homework', icon: 'book-open-outline', iconActive: 'book-open-variant', route: `/${base}/homework` },
      { name: 'profile', title: 'Me', icon: 'account-circle-outline', iconActive: 'account-circle', route: `/${base}/profile` },
    ];
  } else {
    return null;   // admin and any other role don't use the More stack
  }

  const shown = defs.filter((d) => d.visible !== false);
  return (
    <TabBar bottom={insets.bottom}>
      {shown.map((d) => (
        <TabItem key={d.name} def={d} label={d.title} focused={d.name === 'profile'}
          onPress={() => { haptic.tap(); router.replace(d.route as never); }} />
      ))}
    </TabBar>
  );
}
