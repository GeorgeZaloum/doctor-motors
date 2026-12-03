import type { ReactNode } from "react";

import { SiteFooter } from "@/components/site/site-footer";
import { SiteHeader } from "@/components/site/site-header";
import { type LocaleParams, resolveLocale } from "@/i18n/params";

/** The public website's frame: navbar over the page, footer under it. */
export default async function SiteLayout({ children, ...props }: LocaleParams & { children: ReactNode }) {
  // Layouts render in parallel with pages: each one sets the locale itself, or the route turns dynamic.
  await resolveLocale(props);
  return (
    <>
      <SiteHeader />
      {children}
      <SiteFooter />
    </>
  );
}
