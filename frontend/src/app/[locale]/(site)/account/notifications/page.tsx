import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { EmptyState, LoadError, PageHeader } from "@/components/account/bits";
import { Inbox } from "@/components/account/inbox";
import { Pager, pageFrom } from "@/components/ui/pager";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { ACCOUNT_PAGE_SIZE, accountList } from "@/lib/account/server";
import type { components } from "@/lib/api/schema";
import type { Search } from "@/lib/auth/search";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account.notifications" });
  return { title: t("title"), robots: { index: false } };
}

export default async function NotificationsPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Account.notifications" });
  const pager = await getTranslations({ locale, namespace: "Account.pager" });
  const search = await searchParams;
  const list = await accountList<components["schemas"]["Notification"]>("notifications/", pageFrom(search));
  const f = await serverFormat(locale);

  return (
    <div className="grid gap-8">
      <PageHeader title={t("title")} subtitle={t("subtitle")} />
      {!list ? (
        <LoadError>{t("down")}</LoadError>
      ) : list.rows.length ? (
        <div className="grid gap-6">
          <Inbox
            items={list.rows.map((row) => ({
              id: row.id,
              title: ar ? row.title_ar : row.title_en,
              body: ar ? row.body_ar : row.body_en,
              link: row.link,
              when: f.dateTime(row.created_at),
              read: Boolean(row.read_at),
            }))}
          />
          <Pager
            pagination={list.pagination}
            search={search}
            base="/account/notifications"
            pageSize={ACCOUNT_PAGE_SIZE}
            labels={{ previous: pager("previous"), next: pager("next"), page: pager("page") }}
          />
        </div>
      ) : (
        <EmptyState>{t("empty")}</EmptyState>
      )}
    </div>
  );
}
