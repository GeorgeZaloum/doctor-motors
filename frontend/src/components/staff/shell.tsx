"use client";

import {
  ArrowLeftRight,
  BadgePercent,
  BookOpen,
  Building2,
  CalendarClock,
  CalendarRange,
  CarFront,
  ClipboardCheck,
  FileText,
  Globe,
  Handshake,
  KeyRound,
  Landmark,
  LayoutDashboard,
  type LucideIcon,
  Menu,
  ScrollText,
  ShieldCheck,
  Sparkles,
  Timer,
  UserRound,
  Users,
  Wallet,
  Warehouse,
  X,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { type ReactNode, useEffect, useState } from "react";

import { SignOutButton } from "@/components/account/account-nav";
import { BrandMark } from "@/components/site/brand-mark";
import { LocaleSwitch, ThemeToggle } from "@/components/site/switches";
import { Link, usePathname } from "@/i18n/navigation";
import type { Role } from "@/lib/auth/claims";
import { hrefOf, navFor, type SectionKey } from "@/lib/staff/nav";
import { cn } from "@/lib/utils";

const ICONS: Record<SectionKey, LucideIcon> = {
  dashboard: LayoutDashboard,
  cars: CarFront,
  inspections: ClipboardCheck,
  transfers: ArrowLeftRight,
  leads: Sparkles,
  drives: Timer,
  reservations: CalendarClock,
  deals: Handshake,
  buying: Warehouse,
  bookings: KeyRound,
  fleet: CalendarRange,
  customers: Users,
  invoices: FileText,
  payments: Wallet,
  finance: Landmark,
  promotions: BadgePercent,
  slots: Globe,
  branches: Building2,
  staff: ShieldCheck,
  audit: ScrollText,
  catalog: BookOpen,
};

function Nav({ role, onNavigate }: { role: Role; onNavigate?: () => void }) {
  const t = useTranslations("Staff.nav");
  const pathname = usePathname();
  const current = (href: string) => (href === "/staff" ? pathname === href : pathname === href || pathname.startsWith(`${href}/`));
  return (
    <nav aria-label={t("label")} className="grid gap-5">
      {navFor(role).map((group) => (
        <div key={group.key} className="grid gap-1">
          <p className="px-3 text-[0.7rem] font-semibold uppercase tracking-wider text-muted-foreground">{t(`groups.${group.key}`)}</p>
          <ul className="grid gap-0.5">
            {group.sections.map((section) => {
              const href = hrefOf(section);
              const Icon = ICONS[section.key];
              return (
                <li key={section.key}>
                  <Link
                    href={href}
                    onClick={onNavigate}
                    aria-current={current(href) ? "page" : undefined}
                    className={cn(
                      "flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium text-foreground/75 transition-colors",
                      "hover:bg-surface-2 hover:text-foreground aria-[current=page]:bg-accent/12 aria-[current=page]:text-accent-text",
                    )}
                  >
                    <Icon className="size-4 shrink-0" aria-hidden />
                    {t(`sections.${section.key}`)}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function SidebarFoot() {
  const t = useTranslations("Staff.nav");
  return (
    <div className="grid gap-1 border-t border-border pt-4">
      <Link href="/account/profile" className="flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm text-foreground/75 hover:bg-surface-2 hover:text-foreground">
        <UserRound className="size-4" aria-hidden />
        {t("profile")}
      </Link>
      <Link href="/" className="flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm text-foreground/75 hover:bg-surface-2 hover:text-foreground">
        <Globe className="size-4" aria-hidden />
        {t("website")}
      </Link>
      <SignOutButton />
    </div>
  );
}

/** The staff workspace frame: role-based sidebar (a drawer on phones), top bar with the person and branch. */
export function StaffShell({ role, name, branch, children }: { role: Role; name: string; branch: string | null; children: ReactNode }) {
  const t = useTranslations("Staff");
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  useEffect(() => {
    if (!open) return;
    const close = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [open]);

  const brand = (
    <Link href="/staff" className="flex items-center gap-2.5 px-3">
      <BrandMark className="h-7" />
      <span className="grid leading-tight">
        <span className="font-display text-base font-semibold">{t("brand")}</span>
        <span className="text-[0.7rem] text-muted-foreground">{t("workspace")}</span>
      </span>
    </Link>
  );

  return (
    <div className="min-h-dvh bg-background lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
      <aside className="sticky top-0 hidden h-dvh flex-col gap-6 overflow-y-auto border-e border-border bg-surface px-3 py-5 lg:flex">
        {brand}
        <div className="flex-1">
          <Nav role={role} />
        </div>
        <SidebarFoot />
      </aside>

      {open ? (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label={t("nav.label")}>
          <button type="button" aria-label={t("kit.close")} className="absolute inset-0 bg-overlay" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 start-0 flex w-72 max-w-[85vw] flex-col gap-6 overflow-y-auto bg-surface px-3 py-5 shadow-xl">
            <div className="flex items-center justify-between">
              {brand}
              <button type="button" onClick={() => setOpen(false)} className="grid size-10 place-items-center rounded-md hover:bg-surface-2" aria-label={t("kit.close")}>
                <X className="size-5" aria-hidden />
              </button>
            </div>
            <div className="flex-1">
              <Nav role={role} onNavigate={() => setOpen(false)} />
            </div>
            <SidebarFoot />
          </div>
        </div>
      ) : null}

      <div className="min-w-0">
        <header className="sticky top-0 z-40 flex h-16 items-center gap-3 border-b border-border bg-surface/85 px-4 backdrop-blur sm:px-6">
          <button
            type="button"
            className="grid size-10 place-items-center rounded-md hover:bg-surface-2 lg:hidden"
            onClick={() => setOpen(true)}
            aria-label={t("nav.open")}
            aria-expanded={open}
            key={pathname}
          >
            <Menu className="size-5" aria-hidden />
          </button>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">{name}</p>
            <p className="truncate text-xs text-muted-foreground">
              {t(`roles.${role}`)}
              {branch ? ` · ${branch}` : ` · ${t("allBranches")}`}
            </p>
          </div>
          <LocaleSwitch />
          <ThemeToggle />
        </header>
        <main id="main" className="mx-auto grid max-w-[90rem] gap-6 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
