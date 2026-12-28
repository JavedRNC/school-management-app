/**
 * Web-only PDF/print helpers. On web, expo-print just calls window.print() on the
 * whole app and ignores the HTML, so PDFs never get built and an installed iOS PWA
 * prints nothing. These build a real PDF from the payslip/receipt HTML instead.
 *
 * Imported through '@/lib/webPdf' — Metro resolves this file on web and webPdf.ts
 * (a stub) on native, so jspdf/html2canvas are only ever bundled for web.
 */
import html2canvas from 'html2canvas';
import { jsPDF } from 'jspdf';

// A5 portrait at 96dpi (148mm × 210mm) — matches the @page size in the HTML.
const A5_W = 559;
const A5_H = 794;

/** Render a full HTML document offscreen so html2canvas / print see the real layout. */
async function mount(html: string): Promise<{ iframe: HTMLIFrameElement; doc: Document }> {
  const iframe = document.createElement('iframe');
  iframe.setAttribute('aria-hidden', 'true');
  iframe.style.cssText = `position:fixed;left:-10000px;top:0;width:${A5_W}px;height:${A5_H}px;border:0;background:#fff;`;
  document.body.appendChild(iframe);
  const doc = iframe.contentDocument!;
  doc.open();
  doc.write(html);
  doc.close();
  await new Promise((r) => setTimeout(r, 60)); // let layout settle
  try {
    await (doc as Document & { fonts?: FontFaceSet }).fonts?.ready;
  } catch {
    /* fonts API missing — fall back to the delay above */
  }
  return { iframe, doc };
}

/** Swap any cross-origin <img> (e.g. a school logo on the API host) for a data URI so the canvas isn't tainted. */
async function inlineImages(doc: Document): Promise<void> {
  const imgs = Array.from(doc.querySelectorAll('img'));
  await Promise.all(
    imgs.map(async (img) => {
      const src = img.getAttribute('src');
      if (!src || src.startsWith('data:')) return;
      try {
        const res = await fetch(src, { mode: 'cors' });
        const blob = await res.blob();
        const dataUrl: string = await new Promise((resolve, reject) => {
          const fr = new FileReader();
          fr.onload = () => resolve(fr.result as string);
          fr.onerror = reject;
          fr.readAsDataURL(blob);
        });
        img.setAttribute('src', dataUrl);
      } catch {
        img.removeAttribute('src'); // drop a logo we can't load rather than fail the whole PDF
      }
    }),
  );
}

/** Build an A5 PDF from payslip/receipt HTML. */
export async function htmlToPdf(html: string): Promise<Blob> {
  const { iframe, doc } = await mount(html);
  try {
    await inlineImages(doc);
    const target = (doc.querySelector('.wrap') as HTMLElement) ?? doc.body;
    const canvas = await html2canvas(target, {
      scale: 2,
      backgroundColor: '#ffffff',
      useCORS: true,
      logging: false,
      windowWidth: A5_W,
    });
    const pdf = new jsPDF({ unit: 'pt', format: 'a5', orientation: 'portrait' });
    const margin = 16;
    const pageW = pdf.internal.pageSize.getWidth();
    const pageH = pdf.internal.pageSize.getHeight();
    const imgW = pageW - margin * 2;
    const imgH = (canvas.height / canvas.width) * imgW;
    const contentH = pageH - margin * 2;

    if (imgH <= contentH) {
      pdf.addImage(canvas.toDataURL('image/png'), 'PNG', margin, margin, imgW, imgH);
    } else {
      // Taller than one page — slice the canvas vertically across pages.
      const pxPerPt = canvas.width / imgW;
      let srcY = 0;
      let remaining = imgH;
      while (remaining > 0) {
        const sliceHpt = Math.min(contentH, remaining);
        const sliceHpx = Math.round(sliceHpt * pxPerPt);
        const slice = document.createElement('canvas');
        slice.width = canvas.width;
        slice.height = sliceHpx;
        const ctx = slice.getContext('2d')!;
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, slice.width, slice.height);
        ctx.drawImage(canvas, 0, srcY, canvas.width, sliceHpx, 0, 0, canvas.width, sliceHpx);
        pdf.addImage(slice.toDataURL('image/png'), 'PNG', margin, margin, imgW, sliceHpt);
        srcY += sliceHpx;
        remaining -= sliceHpt;
        if (remaining > 0.5) pdf.addPage();
        else break;
      }
    }
    return pdf.output('blob');
  } finally {
    iframe.remove();
  }
}

/** Trigger a browser download of a blob. */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    URL.revokeObjectURL(url);
    a.remove();
  }, 2000);
}

/** Share a PDF via the Web Share API (phones), falling back to a download. */
export async function sharePdf(blob: Blob, filename: string, title: string): Promise<void> {
  const file = new File([blob], filename, { type: 'application/pdf' });
  const nav = navigator as Navigator & {
    canShare?: (d: { files: File[] }) => boolean;
    share?: (d: { files: File[]; title?: string }) => Promise<void>;
  };
  if (nav.canShare?.({ files: [file] }) && nav.share) {
    try {
      await nav.share({ files: [file], title });
      return;
    } catch (e) {
      if ((e as Error)?.name === 'AbortError') return; // user cancelled
    }
  }
  downloadBlob(blob, filename);
}

/** Print the document itself (not the app) via a hidden iframe. */
export async function printHtml(html: string): Promise<void> {
  const { iframe, doc } = await mount(html);
  await inlineImages(doc);
  const win = iframe.contentWindow;
  if (win) {
    win.focus();
    win.print();
  }
  setTimeout(() => iframe.remove(), 1000);
}
