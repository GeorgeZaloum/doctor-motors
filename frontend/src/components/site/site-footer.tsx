import { MapPin, MessageCircle, Phone, ShieldCheck } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";

import { Link } from "@/i18n/navigation";
import { getBranches } from "@/lib/public-api";

import { BrandMark } from "./brand-mark";
import { NAV_LINKS } from "./nav-links";
import { NewsletterForm } from "./newsletter-form";
import { type SocialNetwork, SocialIcon } from "./social-icons";

const SOCIALS: { network: SocialNetwork; href: string; label: string }[] = [
  { network: "instagram", href: "https://instagram.com/", label: "Instagram" },
  { network: "facebook", href: "https://facebook.com/", label: "Facebook" },
  { network: "youtube", href: "https://youtube.com/", label: "YouTube" },
];
const COMPANY_PHONE = "+963110000000";

export async function SiteFooter() {
  const t = await getTranslations("Footer");
  const nav = await getTranslations("Nav");
  const meta = await getTranslations("Meta");
  const locale = await getLocale();
  const branches = (await getBranches()) ?? [];
  const ar = locale === "ar";

  return (
    <footer className="relative mt-24 overflow-hidden border-t border-border bg-surface-2">
      <div aria-hidden className="footer-sweep absolute inset-x-0 top-0 h-px" />
      <div className="mx-auto grid max-w-7xl gap-12 px-5 pb-10 pt-16 sm:px-8 md:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1.3fr]">
        <div>
          <Link href="/" className="inline-flex items-center gap-3 rounded-md">
            <BrandMark className="h-10" />
            <span className="font-display text-2xl font-semibold">{meta("appName")}</span>
          </Link>
          <p className="mt-5 max-w-sm text-sm leading-7 text-muted-foreground">{t("about")}</p>
          <div className="mt-6 inline-flex items-center gap-3 rounded-2xl border border-border bg-surface px-4 py-3 shadow-sm">
            <ShieldCheck aria-hidden className="size-8 shrink-0 text-accent-text" />
            <div>
              <p className="text-sm font-semibold">{t("doctorCheck")}</p>
              <p className="text-xs text-muted-foreground">{t("doctorCheckHint")}</p>
            </div>
          </div>
        </div>

        <nav aria-labelledby="footer-explore">
          <h2 id="footer-explore" className="font-sans text-sm font-semibold tracking-wide text-accent-text">
            {t("explore")}
          </h2>
          <ul className="mt-4 grid gap-1 text-sm">
            {NAV_LINKS.map(({ key, href }) => (
              <li key={key}>
                <Link
                  href={href}
                  className="inline-flex min-h-9 items-center text-foreground/75 transition-colors hover:text-foreground"
                >
                  {nav(key)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div>
          <h2 className="font-sans text-sm font-semibold tracking-wide text-accent-text">{t("branches")}</h2>
          <ul className="mt-4 grid gap-3 text-sm">
            {branches.slice(0, 5).map((branch) => (
              <li key={branch.id} className="flex gap-2">
                <MapPin aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                <span>
                  <span className="block font-medium">{ar ? branch.name_ar : branch.name_en}</span>
                  <span className="block text-muted-foreground">{ar ? branch.city_ar : branch.city_en}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <h2 className="font-sans text-sm font-semibold tracking-wide text-accent-text">{t("newsletter")}</h2>
          <p className="mt-2 text-sm text-muted-foreground">{t("newsletterHint")}</p>
          <NewsletterForm />
          <h2 className="mt-8 font-sans text-sm font-semibold tracking-wide text-accent-text">{t("contact")}</h2>
          <div className="mt-3 flex flex-wrap gap-2 text-sm">
            <a
              href={`tel:${COMPANY_PHONE}`}
              className="inline-flex min-h-11 items-center gap-2 rounded-full border border-border bg-surface px-4 transition-colors hover:border-border-strong"
            >
              <Phone aria-hidden className="size-4" />
              {t("call")}
            </a>
            <a
              href={`https://wa.me/${COMPANY_PHONE.slice(1)}`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center gap-2 rounded-full border border-border bg-surface px-4 transition-colors hover:border-border-strong"
            >
              <MessageCircle aria-hidden className="size-4" />
              {t("whatsapp")}
            </a>
          </div>
        </div>
      </div>

      {/* Decoration, not text: the name is drawn by CSS (::before), so it is not read out or checked as content. */}
      <p
        aria-hidden
        data-text={meta("appName")}
        className="pointer-events-none select-none whitespace-nowrap px-5 text-center font-display text-[clamp(3rem,13vw,11rem)] font-bold leading-none text-foreground/[0.05] before:content-[attr(data-text)]"
      />

      <div className="border-t border-border">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-5 py-5 text-sm text-muted-foreground sm:flex-row sm:px-8">
          <div className="text-center sm:text-start">
            <p>
              © {new Date().getFullYear()} {meta("appName")}. {t("rights")}
            </p>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/privacy" className="inline-flex min-h-11 items-center hover:text-foreground">
              {t("privacy")}
            </Link>
            <Link href="/terms" className="inline-flex min-h-11 items-center hover:text-foreground">
              {t("terms")}
            </Link>
            <span className="flex items-center">
              {SOCIALS.map(({ network, href, label }) => (
                <a
                  key={network}
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={label}
                  className="grid size-11 place-items-center rounded-full transition-colors hover:bg-surface hover:text-accent-text"
                >
                  <SocialIcon network={network} />
                </a>
              ))}
            </span>
          </div>
        </div>
      </div>
    </footer>
  );
}
