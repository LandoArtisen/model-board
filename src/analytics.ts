// Google Analytics 4. Paste the property's Measurement ID (looks like "G-XXXXXXXXXX") between the quotes,
// then run `npm run build` and commit docs/. While it is empty nothing is loaded and nothing is sent.
export const GA_MEASUREMENT_ID = 'G-T3418C64V9';

type Gtag = (...args: unknown[]) => void;
declare global {
  interface Window { dataLayer?: unknown[]; gtag?: Gtag }
}

const VALID = /^G-[A-Z0-9]{6,12}$/;

/** Loads Google's tag once. Returns true when tracking is on. */
export function startAnalytics(id: string = GA_MEASUREMENT_ID): boolean {
  if (!VALID.test(id) || typeof window === 'undefined' || window.gtag) return false;
  window.dataLayer = window.dataLayer ?? [];
  // Google's tag reads the `arguments` object itself, so this must be a plain function.
  window.gtag = function gtag() {
    // eslint-disable-next-line prefer-rest-params
    window.dataLayer!.push(arguments);
  } as Gtag;
  window.gtag('js', new Date());
  window.gtag('config', id);
  const s = document.createElement('script');
  s.async = true;
  s.src = `https://www.googletagmanager.com/gtag/js?id=${id}`;
  document.head.appendChild(s);
  return true;
}

/** Records what a visitor picked (a role, a task). Does nothing when tracking is off. */
export function track(event: string, params: Record<string, string>): void {
  window.gtag?.('event', event, params);
}
