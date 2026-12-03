"use client";

import { Bell, CalendarCheck, CarFront, Handshake, KeyRound, LayoutDashboard, LogOut, Receipt, UserRound } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";

import { signOut } from "@/components/auth/auth-client";
import { Link, usePathname } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

/** Account sections. Staff accounts see only their own profile and inbox (their tools are a later phase). */
const SECTIONS = [
  { key: "overview", href: "/account", icon: LayoutDashboard, customer: false },
  { key: "bookings", href: "/account/bookings", icon: CalendarCheck, customer: true },
  { key: "purchases", href: "/account/purchases", icon: CarFront, customer: true },
  { key: "rentals", href: "/account/rentals", icon: KeyRound, customer: true },
  { key: "sell", href: "/account/sell", icon: Handshake, customer: true },
  { key: "payments", href: "/account/payments", icon: Receipt, customer: true },
  { key: "notifications", href: "/account/notifications", icon: Bell, customer: false },
  { key: "profile", href: "/account/profile", icon: UserRound, customer: false },
] as const;

const item =
  "flex min-h-11 shrink-0 items-center gap-3 whitespace-nowrap rounded-full px-4 text-sm font-medium transition-colors lg:rounded-lg";

export function AccountNav({ unread, staff }: { unread: number; staff: boolean }) {
  const t = useTranslations("Account");
  const pathname = usePathname();
  const isCurrent = (href: string) => (href === "/account" ? pathname === href : pathname.startsWith(href));
  return (
    <nav aria-label={t("nav.label")} className="-mx-5 overflow-x-auto px-5 [scrollbar-width:none] lg:mx-0 lg:overflow-visible lg:px-0">
      <ul className="flex gap-2 lg:grid lg:gap-1">
        {SECTIONS.filter((section) => !(staff && section.customer)).map(({ key, href, icon: Icon }) => (
          <li key={key}>
            <Link
              href={href}
              aria-current={isCurrent(href) ? "page" : undefined}
              className={cn(
                item,
                "text-foreground/75 hover:bg-surface-2 hover:text-foreground",
                "aria-[current=page]:bg-accent/12 aria-[current=page]:text-accent-text",
              )}
            >
              <Icon className="size-4" aria-hidden />
              {t(`nav.${key}`)}
              {key === "notifications" && unread > 0 ? (
                // `relative`: the screen-reader label is absolutely positioned; without a positioned ancestor inside
                // the scrolling row it lands off-screen in RTL and widens the whole page.
                <span className="relative ms-auto grid min-w-5 place-items-center rounded-full bg-accent px-1.5 text-[0.7rem] font-semibold text-on-accent">
                  <span className="sr-only">{t("nav.unread", { count: unread })}</span>
                  <span aria-hidden>{unread > 99 ? "99+" : unread}</span>
                </span>
              ) : null}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function SignOutButton() {
  const t = useTranslations("Account");
  const locale = useLocale();
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      disabled={busy}
      aria-busy={busy || undefined}
      onClick={() => {
        setBusy(true);
        void signOut(locale);
      }}
      className={cn(item, "w-full text-foreground/75 hover:bg-destructive/8 hover:text-destructive disabled:opacity-60")}
    >
      <LogOut className="size-4 rtl:-scale-x-100" aria-hidden />
      {busy ? t("signingOut") : t("signOut")}
    </button>
  );
}
