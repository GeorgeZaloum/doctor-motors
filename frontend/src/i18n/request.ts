import { hasLocale } from "next-intl";
import { getRequestConfig } from "next-intl/server";

import { routing } from "./routing";

export default getRequestConfig(async ({ requestLocale }) => {
  const requested = await requestLocale;
  const locale = hasLocale(routing.locales, requested) ? requested : routing.defaultLocale;

  return {
    locale,
    messages: (await import(`../../messages/${locale}.json`)).default,
    // Latin digits in both languages keep amounts and IDs consistent with the API.
    formats: {
      number: {
        percent: { style: "percent", maximumFractionDigits: 1, numberingSystem: "latn" },
        integer: { maximumFractionDigits: 0, numberingSystem: "latn" },
      },
      dateTime: {
        short: { day: "numeric", month: "short", year: "numeric", numberingSystem: "latn" },
      },
    },
  };
});
