import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";

import { Hero } from "@/components/home/hero";
import { BranchesStats } from "@/components/home/branches-stats";
import { DoctorCheck } from "@/components/home/doctor-check";
import { FinalCta } from "@/components/home/final-cta";
import { OffersSection } from "@/components/home/offers-section";
import { Promises } from "@/components/home/promises";
import { QuickSearch } from "@/components/home/quick-search";
import { RoadWindows } from "@/components/home/road-windows";
import { SellTeaser } from "@/components/home/sell-teaser";
import { Services } from "@/components/home/services";
import { SmoothScroll } from "@/components/home/smooth-scroll";
import { clientMessages } from "@/i18n/client-messages";
import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { getBranches, getFacets, getOptions, getShowcase, getShowroomCount } from "@/lib/public-api";

export default async function HomePage(props: LocaleParams) {
  await resolveLocale(props);
  const t = await getTranslations("Home");
  // The six offers the management picked; refreshed in the background every minute (ISR).
  const [showcase, facets, options, branches, carsListed] = await Promise.all([
    getShowcase(),
    getFacets(),
    getOptions(),
    getBranches(),
    getShowroomCount(),
  ]);
  const checkCategories = options?.doctor_check ?? [];
  const checkPoints = checkCategories.reduce((sum, category) => sum + category.items.length, 0) || 91;
  return (
    <main id="main">
      {/* The hero's captions and paint picker are client components: they need the Home messages. */}
      <NextIntlClientProvider messages={await clientMessages("Home")}>
      <Hero>
        <div className="pointer-events-none relative mx-auto flex h-full max-w-7xl flex-col items-center px-5 pt-28 text-center sm:pt-32">
          <p className="inline-block rounded-full border border-border-strong bg-surface/60 px-4 py-1.5 text-sm tracking-wide text-accent-text backdrop-blur">
            {t("eyebrow")}
          </p>
          <h1 className="mt-5 text-5xl font-semibold sm:text-7xl">{t("title")}</h1>
          <p className="mx-auto mt-4 max-w-xl text-base text-muted-foreground sm:text-lg">{t("subtitle")}</p>
          <div className="pointer-events-auto mt-7 flex flex-wrap justify-center gap-3">
            <Link href="/showroom" className={buttonVariants({ variant: "accent", size: "lg", className: "px-7" })}>
              {t("browse")}
            </Link>
            <Link href="/sell" className={buttonVariants({ variant: "outline", size: "lg", className: "px-7" })}>
              {t("valuate")}
            </Link>
          </div>
        </div>
      </Hero>
      <OffersSection entries={showcase ?? []} />
      <QuickSearch facets={facets} bodyTypes={options?.body_types ?? []} />
      <DoctorCheck categories={checkCategories} />
      <RoadWindows />
      <Services />
      <SellTeaser />
      <BranchesStats branches={branches ?? []} carsListed={carsListed} checkPoints={checkPoints} />
      <Promises />
      <FinalCta />
      <SmoothScroll />
      </NextIntlClientProvider>
    </main>
  );
}
