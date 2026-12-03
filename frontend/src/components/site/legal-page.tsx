import { getTranslations } from "next-intl/server";

/** Terms and privacy: plain readable text from messages (`Legal.<page>.sections` = [{title, body}]). */
export async function LegalPage({ locale, page }: { locale: "ar" | "en"; page: "terms" | "privacy" }) {
  const t = await getTranslations({ locale, namespace: "Legal" });
  const sections = t.raw(`${page}.sections`) as { title: string; body: string }[];
  return (
    <main id="main" className="min-h-dvh bg-background pb-24 pt-32">
      <article className="mx-auto grid max-w-3xl gap-8 px-5 sm:px-8">
        <header className="grid gap-3 border-b border-border pb-8">
          <h1 className="font-display text-4xl font-semibold sm:text-5xl">{t(`${page}.title`)}</h1>
          <p className="text-muted-foreground">{t(`${page}.intro`)}</p>
          <p className="text-sm text-muted-foreground">{t("updated")}</p>
        </header>
        {sections.map((section, index) => (
          <section key={section.title} className="grid gap-2">
            <h2 className="text-xl font-semibold">
              {index + 1}. {section.title}
            </h2>
            <p className="leading-relaxed text-foreground/85">{section.body}</p>
          </section>
        ))}
      </article>
    </main>
  );
}
