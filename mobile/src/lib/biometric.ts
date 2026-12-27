/**
 * Biometric staff attendance (F56) — phone mode.
 *
 * The phone holds a key in secure hardware and signs a short-lived challenge at check-in; only the public key is sent
 * to the server. Generating a hardware keypair and signing with a biometric gate needs a native module, which only
 * exists in a development/EAS build (not Expo Go) — so the actual signer is *injected* at runtime via
 * `setBiometricSigner`, and this file compiles and runs without that dependency. Until a signer is injected, the app
 * uses the mock signer when `EXPO_PUBLIC_BIOMETRIC_MOCK=1` (the server honours "MOCK" only when its own BIOMETRIC_MOCK
 * is on, i.e. dev/QA), and otherwise reports that biometric isn't available on this build.
 */
import * as SecureStore from 'expo-secure-store';

import { api } from './api';
import type { MyBiometricDevice } from './types';

const STORE_KEY = 'biometric_device';

export interface BiometricSigner {
  /** Whether this build can generate a hardware key and sign (false → the app guides the user to the office). */
  available(): Promise<boolean>;
  /** Create (or reuse) a hardware keypair behind the biometric prompt; return the public key for registration. */
  enroll(): Promise<{ public_key: string; key_alg: 'ed25519' | 'ecdsa-p256' }>;
  /** Prompt for face/fingerprint and sign the challenge bytes with the hardware private key. Returns base64. */
  sign(challenge: string): Promise<string>;
}

// 32 zero bytes — a well-formed ed25519 public key for the mock build (the server's MOCK path ignores the signature).
const MOCK_PUBLIC_KEY = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=';

const mockSigner: BiometricSigner = {
  available: async () => true,
  enroll: async () => ({ public_key: MOCK_PUBLIC_KEY, key_alg: 'ed25519' }),
  sign: async () => 'MOCK',
};

const unavailableSigner: BiometricSigner = {
  available: async () => false,
  enroll: async () => { throw new Error('Biometric sign-in needs the full school app. Please ask your school office.'); },
  sign: async () => { throw new Error('Biometric sign-in is not available on this build.'); },
};

let injected: BiometricSigner | null = null;

/** A development/EAS build wires its real hardware signer here at start-up. */
export function setBiometricSigner(signer: BiometricSigner) {
  injected = signer;
}

function signer(): BiometricSigner {
  if (injected) return injected;
  if (process.env.EXPO_PUBLIC_BIOMETRIC_MOCK === '1') return mockSigner;
  return unavailableSigner;
}

export async function biometricAvailable(): Promise<boolean> {
  return signer().available();
}

/** Register this phone with the server (status: pending until the principal approves). */
export async function registerDevice(platform: string, label: string): Promise<MyBiometricDevice> {
  const { public_key, key_alg } = await signer().enroll();
  const dev = await api<MyBiometricDevice>('/biometric/devices', { body: { label, platform, public_key, key_alg } });
  if (dev.id != null) await SecureStore.setItemAsync(STORE_KEY, String(dev.id));
  return dev;
}

export async function myDevice(): Promise<MyBiometricDevice> {
  return api<MyBiometricDevice>('/biometric/devices/me');
}

/** Get a fresh challenge and sign it. Returns the base64 signature to send with check-in/out, or undefined if the
 *  school isn't in phone mode. Throws (with a user-facing message) if the device isn't approved or can't sign. */
export async function signForAttendance(): Promise<string> {
  const { challenge } = await api<{ challenge: string; expires_in: number }>('/biometric/challenge', { body: {} });
  return signer().sign(challenge);
}
