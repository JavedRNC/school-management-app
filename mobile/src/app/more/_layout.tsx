import { Stack } from 'expo-router';
import { View } from 'react-native';

import { MoreTabBar } from '@/components/MoreTabBar';
import { RoleGuard } from '@/components/RoleGuard';
import { StackedContext } from '@/components/ui';

/** School "More" pages (calendar, settings, archive, privacy, plan) opened over the tabs.
 *  The role's bottom bar is kept at the foot (as a flex sibling, so content sits above it) so navigation
 *  never disappears on a drill-down screen — see MoreTabBar. */
export default function MoreLayout() {
  return (
    <RoleGuard roles={['principal', 'vice_principal', 'coordinator', 'accountant', 'teacher', 'student', 'parent']}>
      <StackedContext.Provider value>
        <View style={{ flex: 1 }}>
          <View style={{ flex: 1 }}>
            <Stack screenOptions={{ headerShown: false, animation: 'slide_from_right' }} />
          </View>
          <MoreTabBar />
        </View>
      </StackedContext.Provider>
    </RoleGuard>
  );
}
