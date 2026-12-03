/**
 * Money as people write it on a car lot: "$25,900", "$0.15" - the currency symbol, no ".00" on whole amounts.
 * The amount is wrapped in Unicode isolates (LRI ... PDI) so that inside Arabic text the bidi algorithm keeps
 * "$25,900" together instead of moving the symbol to the far side. Works on the server and in the browser.
 */
const cache = new Map<string, Intl.NumberFormat>();

function formatter(currency: string, cents: boolean, compact: boolean): Intl.NumberFormat {
  const key = `${currency}|${cents}|${compact}`;
  let found = cache.get(key);
  if (!found) {
    found = new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      currencyDisplay: "narrowSymbol",
      minimumFractionDigits: cents ? 2 : 0,
      maximumFractionDigits: compact ? 1 : 2,
      notation: compact ? "compact" : "standard",
    });
    cache.set(key, found);
  }
  return found;
}

export function formatMoney(value: string | number | null | undefined, currency: string, { compact = false } = {}): string {
  const amount = Number(value ?? 0);
  const cents = !compact && Math.round(amount * 100) % 100 !== 0;
  return `\u2066${formatter(currency, cents, compact).format(Number.isFinite(amount) ? amount : 0)}\u2069`;
}
