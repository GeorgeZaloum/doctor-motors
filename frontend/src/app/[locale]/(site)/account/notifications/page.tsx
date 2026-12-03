import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { EmptyState, LoadError, PageHeader } from "@/components/account/bits";
import { Inbox } from "@/components/account/inbox";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { accountRead } from "@/lib/account/server";
import type { components } from "@/lib/api/schema";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account.notifications" });
  return { title: t("title"), robots: { index: false } };
}

export default async function NotificationsPage(props: LocaleParams) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Account.notifications" });
  const rows = await accountRead<components["schemas"]["Notification"][]>("notifications/?page_size=50");
  const f = await serverFormat(locale);

  return (
    <div className="grid gap-8">
      <PageHeader title={t("title")} subtitle={t("subtitle")} />
      {!rows ? (
        <LoadError>{t("down")}</LoadError>
      ) : rows.length ? (
        <Inbox
          items={rows.map((row) => ({
            id: row.id,
            title: ar ? row.title_ar : row.title_en,
            body: ar ? row.body_ar : row.body_en,
            link: row.link,
            when: f.dateTime(row.created_at),
            read: Boolean(row.read_at),
          }))}
        />
      ) : (
        <EmptyState>{t("empty")}</EmptyState>
      )}
    </div>
  );
}
