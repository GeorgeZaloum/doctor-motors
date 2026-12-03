import { ArrowUpRight, MapPin } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";

/** The last word before the footer: come and drive one. */
export async function FinalCta() {
  const t = await getTranslations("Home.final");
  return (
    <section aria-labelledby="final-title" className="relative isolate overflow-hidden py-28 sm:py-36">
      <div aria-hidden className="final-glow absolute inset-0 -z-10" />
      <div className="mx-auto max-w-3xl px-5 text-center">
        <h2 id="final-title" className="text-4xl font-semibold sm:text-6xl">
          {t("title")}
        </h2>
        <p className="mx-auto mt-5 max-w-xl text-lg text-muted-foreground">{t("body")}</p>
        <div className="mt-10 flex flex-wrap justify-center gap-3">
          <Link href="/showroom" className={buttonVariants({ variant: "accent", size: "lg", className: "px-8" })}>
            {t("testDrive")}
            <ArrowUpRight aria-hidden className="rtl:-scale-x-100" />
          </Link>
          <Link href="/branches" className={buttonVariants({ variant: "outline", size: "lg", className: "px-8" })}>
            <MapPin aria-hidden />
            {t("visit")}
          </Link>
        </div>
      </div>
    </section>
  );
}
