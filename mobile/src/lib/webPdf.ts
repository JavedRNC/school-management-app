/**
 * Native stub for the web-only PDF helpers (see webPdf.web.ts). Metro resolves this
 * file on iOS/Android, which keeps jspdf/html2canvas out of the native bundle. These
 * are never called on native — the payslip/receipt code uses expo-print there — so
 * they just guard against an accidental call.
 */
const webOnly = (): never => {
  throw new Error('PDF helper is web-only');
};

export async function htmlToPdf(_html: string): Promise<Blob> {
  return webOnly();
}

export function downloadBlob(_blob: Blob, _filename: string): void {
  webOnly();
}

export async function sharePdf(_blob: Blob, _filename: string, _title: string): Promise<void> {
  webOnly();
}

export async function printHtml(_html: string): Promise<void> {
  webOnly();
}
