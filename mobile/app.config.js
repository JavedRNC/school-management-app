// Normal builds use app.json unchanged. The app's browser tests (mobile/e2e) build a web copy that talks to a
// throw-away local server; they pass its address in PRANGAN_APP_E2E_API.
//
// appEnv marks a dev/test build (it drives IS_DEV_APP, which shows the sign-in demo cards and the "test app"
// badge). The prod build never sets it, so demo cards stay OFF on prod by default (fail-safe). A non-prod web
// deploy (e.g. the PWA on Render) can opt in by setting PRANGAN_APP_ENV=dev|test in its build env; the e2e web
// build marks itself 'test' so its demo cards show.
module.exports = ({ config }) => {
  const extra = { ...config.extra };
  if (process.env.PRANGAN_APP_E2E_API) {
    extra.apiUrl = process.env.PRANGAN_APP_E2E_API;
    extra.appEnv = extra.appEnv ?? 'test';
  }
  if (process.env.PRANGAN_APP_ENV) extra.appEnv = process.env.PRANGAN_APP_ENV;
  return { ...config, extra };
};
