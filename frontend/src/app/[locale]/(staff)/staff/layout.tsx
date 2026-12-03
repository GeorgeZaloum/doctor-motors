import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";

import { StaffShell } from "@/components/staff/shell";
import { clientMessages } from "@/i18n/client-messages";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { getMe } from "@/lib/auth/session";
import { branchNames, requireStaff } from "@/lib/staff/server";

export const metadata: Metadata = { robots: { index: false, follow: false } };

/** The staff workspace: its own frame (no public navbar), staff roles only. Each page checks its own section. */
export default async function StaffLayout({ children, ...props }: LocaleParams & { children: ReactNode }) {
  const locale = await resolveLocale(props);
  const session = await requireStaff(locale, "/staff");
  const [me, branches] = await Promise.all([getMe(session), branchNames(locale === "ar")]);
  return (
    <NextIntlClientProvider messages={await clientMessages("Staff", "Account", "Errors")}>
      <StaffShell
        role={session.role}
        name={me?.user.full_name || me?.user.email || ""}
        branch={session.branchId ? (branches.get(session.branchId) ?? null) : null}
      >
        {children}
      </StaffShell>
    </NextIntlClientProvider>
  );
}
