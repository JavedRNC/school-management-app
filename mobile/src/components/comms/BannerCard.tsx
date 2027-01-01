import { LinearGradient } from 'expo-linear-gradient';
import { useState } from 'react';
import { Image, View, ViewStyle } from 'react-native';
import { Text } from 'react-native-paper';

import { Icon, PressScale } from '@/components/ui';
import { getBaseUrl } from '@/lib/api';
import { radius, space, useAppTheme } from '@/lib/theme';
import type { Banner } from '@/lib/types';

import { bannerGradient } from './util';

type Previewable = Pick<Banner, 'title' | 'text' | 'image_url' | 'color'> & { platform?: boolean };

const FILL = { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 } as const;

/** The banner's shape everywhere: the home-screen card, the pop-up and the previews (the server makes photos 2400×1000). */
export const BANNER_RATIO = 12 / 5;

/** Uploaded photos come back as a server-relative "/media/..." path; external ones are full https links. */
export function imageUri(url: string): string | null {
  if (url.startsWith('https://')) return url;
  if (url.startsWith('/media/')) return `${getBaseUrl().replace(/\/+$/, '')}${url}`;
  return null;
}

/** One banner: a colour gradient (or an image behind a readable scrim) with a soft sheen, a single
 *  outlined-ring motif, and a clear title/caption hierarchy. */
export function BannerCard({ banner, onPress, style }: {
  banner: Previewable; onPress?: () => void; style?: ViewStyle;
}) {
  const t = useAppTheme();
  const [height, setHeight] = useState(150);           // measured: the card's width sets its height (12:5)
  const [imgFailed, setImgFailed] = useState(false);
  const uri = banner.image_url ? imageUri(banner.image_url) : null;
  const showImage = !!uri && !imgFailed;
  const [c1, c2] = bannerGradient(t, banner.color);
  return (
    <PressScale onPress={onPress} style={style}>
      <View onLayout={(e) => setHeight(e.nativeEvent.layout.height || 150)}
        style={{ width: '100%', aspectRatio: BANNER_RATIO, borderRadius: radius.xl, overflow: 'hidden', backgroundColor: c1,
        borderWidth: 1, borderColor: 'rgba(255,255,255,0.14)',
        shadowColor: c1, shadowOpacity: 0.38, shadowRadius: 16, shadowOffset: { width: 0, height: 8 }, elevation: 6 }}>
        <LinearGradient colors={[c1, c2]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={FILL} />
        {showImage ? (
          <>
            <Image source={{ uri: uri! }} onError={() => setImgFailed(true)} resizeMode="cover" style={FILL} />
            {/* bottom-weighted scrim keeps the title legible over any photo */}
            <LinearGradient colors={['rgba(0,0,0,0.04)', 'rgba(0,0,0,0.34)', 'rgba(0,0,0,0.74)']} locations={[0, 0.5, 1]} style={FILL} />
          </>
        ) : (
          <>
            {/* soft top sheen for depth */}
            <LinearGradient colors={['rgba(255,255,255,0.22)', 'rgba(255,255,255,0)']} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }}
              style={{ position: 'absolute', top: 0, left: 0, right: 0, height: height * 0.62 }} />
            {/* one large outlined ring + a small accent dot, instead of scattered filled circles */}
            <View style={{ position: 'absolute', width: height * 1.15, height: height * 1.15, borderRadius: height,
              right: -height * 0.38, bottom: -height * 0.52, borderWidth: 2, borderColor: 'rgba(255,255,255,0.16)' }} />
            <View style={{ position: 'absolute', width: 10, height: 10, borderRadius: 5, right: height * 0.3, top: height * 0.22, backgroundColor: 'rgba(255,255,255,0.5)' }} />
            <View style={{ position: 'absolute', right: space.lg, top: space.lg, opacity: 0.2 }}>
              <Icon name="bullhorn-variant" size={42} color="#fff" />
            </View>
          </>
        )}
        <View style={{ flex: 1, padding: space.lg, justifyContent: 'flex-end' }}>
          {banner.platform ? (
            <View style={{ position: 'absolute', top: space.md, left: space.md, flexDirection: 'row', alignItems: 'center', gap: 4,
              backgroundColor: 'rgba(255,255,255,0.22)', borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 3 }}>
              <Icon name="shield-star" size={12} color="#fff" />
              <Text variant="labelSmall" style={{ color: '#fff', fontWeight: '800', letterSpacing: 0.3 }}>VidyaMesh</Text>
            </View>
          ) : null}
          <Text variant="titleLarge" numberOfLines={2} style={{ color: '#fff', fontWeight: '800', letterSpacing: 0.2 }}>{banner.title || 'Banner title'}</Text>
          {banner.text ? (
            <Text variant="bodyMedium" numberOfLines={2} style={{ color: 'rgba(255,255,255,0.92)', marginTop: 3, lineHeight: 19 }}>{banner.text}</Text>
          ) : null}
        </View>
      </View>
    </PressScale>
  );
}
