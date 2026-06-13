/**
 * @explanation ../../../src/ai_cli_gateway/EXPLANATION.md
 * @module react_native (image attach for AI CLI chat)
 *
 * Pick/capture images and return compressed base64 data URLs ready to POST to the
 * gateway as `images`. We downscale the longest edge to <=1024px and JPEG-encode
 * at 0.7 so the request body stays small; the gateway decodes these to temp files
 * that `claude` reads via the Read tool (its only headless vision path).
 */
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';

export const MAX_IMAGES = 4;
const MAX_EDGE = 1024;
const QUALITY = 0.7;

interface SourceImage {
  uri: string;
  width: number;
  height: number;
}

/** Resize (only if larger than MAX_EDGE, preserving ratio) + JPEG-compress -> data URL. */
async function toCompressedDataUrl(asset: SourceImage): Promise<string> {
  const context = ImageManipulator.manipulate(asset.uri);
  const longest = Math.max(asset.width || 0, asset.height || 0);
  if (longest > MAX_EDGE && asset.width && asset.height) {
    if (asset.width >= asset.height) {
      context.resize({ width: MAX_EDGE });
    } else {
      context.resize({ height: MAX_EDGE });
    }
  }
  const rendered = await context.renderAsync();
  const result = await rendered.saveAsync({ compress: QUALITY, format: SaveFormat.JPEG, base64: true });
  return `data:image/jpeg;base64,${result.base64 ?? ''}`;
}

/**
 * Open the photo library (multi-select, capped to the remaining slots) and return
 * compressed data URLs. Returns [] if permission denied or the user cancels.
 */
export async function pickImagesAsDataUrls(existingCount: number): Promise<string[]> {
  const remaining = Math.max(0, MAX_IMAGES - existingCount);
  if (remaining === 0) return [];
  const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
  if (!perm.granted) return [];
  const res = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ['images'],
    allowsMultipleSelection: true,
    selectionLimit: remaining,
    quality: 1,
  });
  if (res.canceled) return [];
  const assets = (res.assets ?? []).slice(0, remaining);
  return Promise.all(
    assets.map((a) => toCompressedDataUrl({ uri: a.uri, width: a.width, height: a.height })),
  );
}

/** Capture a single photo with the camera and return its compressed data URL (or null). */
export async function captureImageAsDataUrl(): Promise<string | null> {
  const perm = await ImagePicker.requestCameraPermissionsAsync();
  if (!perm.granted) return null;
  const res = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 1 });
  if (res.canceled || !res.assets || res.assets.length === 0) return null;
  const a = res.assets[0];
  return toCompressedDataUrl({ uri: a.uri, width: a.width, height: a.height });
}
