import { getTranslations } from "next-intl/server";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";

export default async function NotFound() {
  const t = await getTranslations("NotFound");
  const common = await getTranslations("Common");
  return (
    <main id="main" className="grid min-h-dvh place-items-center px-6 text-center">
      <div className="max-w-md">
        <p className="font-display text-7xl text-accent-text">404</p>
        <h1 className="mt-4 text-2xl">{t("title")}</h1>
        <p className="mt-2 text-muted-foreground">{t("body")}</p>
        <Link href="/" className={buttonVariants({ className: "mt-8" })}>
          {common("backHome")}
        </Link>
      </div>
    </main>
  );
}
