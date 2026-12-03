"use client";

import { Menu, UserRound, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { Dialog } from "radix-ui";
import { useEffect, useRef, useState } from "react";

import { buttonVariants } from "@/components/ui/button";
import { Link, usePathname } from "@/i18n/navigation";
import { useSignedIn } from "@/lib/auth/use-signed-in";
import { cn } from "@/lib/utils";

import { BrandLogo } from "./brand-mark";
import { LocaleSwitch, ThemeToggle } from "./switches";
import { NAV_LINKS } from "./nav-links";

type Bar = "top" | "scrolled";

/**
 * The site's navbar. Transparent over the hero, frosted glass once the page moves, tucked away while the
 * visitor scrolls down to read and back as soon as they scroll up. Never hides with the menu open or with
 * keyboard focus inside it.
 */
export function SiteHeader() {
  const t = useTranslations("Nav");
  const meta = useTranslations("Meta");
  const pathname = usePathname();
  const signedIn = useSignedIn();
  const [bar, setBar] = useState<Bar>("top");
  const [hidden, setHidden] = useState(false);
  const [open, setOpen] = useState(false);
  const headerRef = useRef<HTMLElement>(null);

  useEffect(() => {
    let last = window.scrollY;
    let frame = 0;
    const update = () => {
      frame = 0;
      const y = window.scrollY;
      setBar(y > 24 ? "scrolled" : "top");
      const focusInside = headerRef.current?.contains(document.activeElement) ?? false;
      if (y < 120 || focusInside) setHidden(false);
      else if (Math.abs(y - last) > 6) setHidden(y > last);
      last = y;
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      cancelAnimationFrame(frame);
    };
  }, []);

  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  return (
    <header
      ref={headerRef}
      data-bar={bar}
      onFocusCapture={() => setHidden(false)}
      className={cn(
        "fixed inset-x-0 top-0 z-40 transition-[transform,background-color,border-color,backdrop-filter] duration-500 ease-[var(--ease-lux)]",
        "border-b border-transparent",
        bar === "scrolled" && "border-glass-border bg-glass backdrop-blur-xl backdrop-saturate-150",
        hidden && !open && "-translate-y-full",
      )}
    >
      <div className="mx-auto flex h-18 max-w-7xl items-center gap-6 px-5 sm:px-8">
        <Link href="/" className="shrink-0 rounded-md" aria-label={meta("appName")}>
          <BrandLogo name={meta("appName")} />
        </Link>

        <nav aria-label={t("primary")} className="hidden flex-1 justify-center lg:flex">
          <ul className="flex items-center gap-1">
            {NAV_LINKS.map(({ key, href }) => (
              <li key={key}>
                <Link
                  href={href}
                  aria-current={isActive(href) ? "page" : undefined}
                  className="group relative inline-flex h-11 items-center px-3.5 text-[0.95rem] font-medium text-foreground/80 transition-colors hover:text-foreground aria-[current=page]:text-foreground"
                >
                  {t(key)}
                  <span
                    aria-hidden
                    className="absolute inset-x-3.5 bottom-2 h-0.5 origin-center scale-x-0 rounded-full bg-accent transition-transform duration-300 ease-[var(--ease-lux)] group-hover:scale-x-100 group-aria-[current=page]:scale-x-100"
                  />
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div className="ms-auto flex items-center gap-1 lg:ms-0">
          <LocaleSwitch className="hidden sm:inline-flex" />
          <ThemeToggle />
          <Link
            href={signedIn ? "/account" : "/login"}
            className={cn(buttonVariants({ variant: "accent", size: "sm" }), "ms-2 hidden px-5 sm:inline-flex")}
          >
            <UserRound aria-hidden />
            {signedIn ? t("account") : t("signIn")}
          </Link>
          <MobileMenu open={open} onOpenChange={setOpen} isActive={isActive} />
        </div>
      </div>
    </header>
  );
}

function MobileMenu({
  open,
  onOpenChange,
  isActive,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  isActive: (href: string) => boolean;
}) {
  const t = useTranslations("Nav");
  const meta = useTranslations("Meta");
  const locale = useLocale();
  const signedIn = useSignedIn();

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Trigger className={cn(buttonVariants({ variant: "ghost", size: "icon" }), "lg:hidden")} aria-label={t("menu")}>
        <Menu aria-hidden />
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Content
          dir={locale === "ar" ? "rtl" : "ltr"}
          className="mobile-sheet fixed inset-0 z-50 flex flex-col bg-background px-6 pb-8 pt-5 data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:animate-in data-[state=open]:fade-in-0"
        >
          <div className="flex items-center justify-between">
            <BrandLogo name={meta("appName")} />
            <Dialog.Close className={buttonVariants({ variant: "ghost", size: "icon" })} aria-label={t("close")}>
              <X aria-hidden />
            </Dialog.Close>
          </div>
          <Dialog.Title className="sr-only">{t("menu")}</Dialog.Title>
          <Dialog.Description className="sr-only">{t("primary")}</Dialog.Description>
          <nav aria-label={t("primary")} className="mt-10 flex-1">
            <ul className="grid gap-1">
              {[{ key: "home" as const, href: "/" }, ...NAV_LINKS].map(({ key, href }, index) => (
                <li key={key} className="mobile-sheet-item" style={{ animationDelay: `${80 + index * 55}ms` }}>
                  <Link
                    href={href}
                    onClick={() => onOpenChange(false)}
                    aria-current={isActive(href) ? "page" : undefined}
                    className="flex min-h-14 items-center justify-between border-b border-border font-display text-3xl font-semibold text-foreground/85 aria-[current=page]:text-accent-text"
                  >
                    {t(key)}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <div className="grid gap-3">
            <div className="flex items-center justify-between gap-2">
              <LocaleSwitch />
              <ThemeToggle withLabel />
            </div>
            <Link
              href={signedIn ? "/account" : "/login"}
              onClick={() => onOpenChange(false)}
              className={cn(buttonVariants({ variant: "accent", size: "lg" }), "w-full ")}
            >
              <UserRound aria-hidden />
              {signedIn ? t("account") : t("signIn")}
            </Link>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
