import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";

import { AccountNav, SignOutButton } from "@/components/account/account-nav";
import { clientMessages } from "@/i18n/client-messages";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { accountRead } from "@/lib/account/server";
import { isStaff } from "@/lib/auth/claims";
import { requireSession } from "@/lib/auth/session";

/** The signed-in area: sections on the side (a scrolling row on phones), the page beside them. */
export default async function AccountLayout({ children, ...props }: LocaleParams & { children: ReactNode }) {
  const locale = await resolveLocale(props);
  const session = await requireSession(locale, "/account");
  const unread = await accountRead<{ unread: number }>("notifications/unread-count/");
  return (
    <NextIntlClientProvider messages={await clientMessages("Account", "Auth", "Profile", "Pay", "Errors")}>
      <div className="mx-auto grid max-w-7xl gap-8 px-5 pb-24 pt-28 sm:px-8 lg:grid-cols-[15rem_minmax(0,1fr)] lg:gap-12 lg:pt-32">
        <aside className="min-w-0 lg:sticky lg:top-28 lg:self-start">
          <AccountNav unread={unread?.unread ?? 0} staff={isStaff(session)} />
          <div className="mt-4 hidden border-t border-border pt-4 lg:block">
            <SignOutButton />
          </div>
        </aside>
        <main id="main" className="min-w-0">
          {children}
          <div className="mt-12 border-t border-border pt-4 lg:hidden">
            <SignOutButton />
          </div>
        </main>
      </div>
    </NextIntlClientProvider>
  );
}
