// What to tell someone about a photo before it is uploaded: too big to upload, or a shape/size that won't fit its spot.
// The same rules live in the app (mobile/src/lib/photo.ts); the server sends each spot's size (/uploads/hint).

export type PhotoSpec = { width: number; height: number; fit: 'cover' | 'contain' | 'banner'; min_width: number; min_height: number; max_bytes: number };

export const MAX_PHOTO_BYTES = 10 * 1024 * 1024;
export const TOO_BIG = 'That photo is over 10 MB. Please choose a photo smaller than 10 MB.';

/** Plain-language warnings for a photo of w×h going into a spot described by spec. Empty when it fits well. */
export function photoWarnings(w: number, h: number, spec: PhotoSpec | null): string[] {
  if (!spec || !w || !h) return [];
  const out: string[] = [];
  const ratio = w / h, target = spec.width / spec.height;
  const off = Math.abs(ratio / target - 1) > 0.08;
  const cut = ratio > target ? 'the sides' : 'the top and bottom';
  const want = `${spec.width}×${spec.height} px`;
  if (off && spec.fit === 'cover') out.push(`Your photo is ${w}×${h} px, but this spot is ${want}, so part of ${cut} will be cut off.`);
  if (off && spec.fit === 'banner') out.push(`Your photo is ${w}×${h} px, a different shape from the banner (${want}). It will show whole with soft blurred edges, or you can choose "Fill the banner" in the preview, which cuts off ${cut}.`);
  const small = spec.fit === 'contain' ? w < spec.min_width && h < spec.min_height : w < spec.min_width || h < spec.min_height;
  if (small) out.push(`It is smaller than ${spec.min_width}×${spec.min_height} px, so it may look blurry.`);
  return out;
}
