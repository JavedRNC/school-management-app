// Post-processes the exported web build (dist/index.html) into an installable PWA.
// Expo's "single" web output uses a default HTML template and ignores app/+html.tsx, so we inject the manifest link,
// theme + Apple "add to Home Screen" meta, the app icon and the service-worker registration here. Idempotent.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const file = resolve(process.cwd(), 'dist', 'index.html');
let html = readFileSync(file, 'utf8');

if (html.includes('rel="manifest"')) {
  console.log('[pwa-inject] already injected, skipping');
  process.exit(0);
}

// Ensure the viewport covers the safe area so standalone iOS gets the notch/home-indicator insets.
html = html.replace(
  /<meta name="viewport"[^>]*>/,
  '<meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no, viewport-fit=cover" />',
);

const head = `
    <link rel="manifest" href="/manifest.json" />
    <meta name="theme-color" content="#1E4D3F" />
    <meta name="apple-mobile-web-app-capable" content="yes" />
    <meta name="mobile-web-app-capable" content="yes" />
    <meta name="apple-mobile-web-app-status-bar-style" content="default" />
    <meta name="apple-mobile-web-app-title" content="VidyaMesh" />
    <link rel="apple-touch-icon" href="/icons/apple-touch-icon.png" />
    <link rel="icon" type="image/png" sizes="192x192" href="/icons/icon-192.png" />
    <script>
      if ('serviceWorker' in navigator) {
        window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
      }
    </script>
  </head>`;
html = html.replace('</head>', head);

writeFileSync(file, html);
console.log('[pwa-inject] injected manifest, icons, Apple meta and service-worker registration into dist/index.html');
