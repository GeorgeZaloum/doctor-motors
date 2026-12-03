"use client";

import { CheckCheck } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { FormAlert } from "@/components/auth/parts";
import { Button } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";
import { cn } from "@/lib/utils";

import { useAction } from "./use-action";

export interface InboxItem {
  id: number;
  title: string;
  body: string;
  link?: string;
  when: string;
  read: boolean;
}

/** Only links inside this site are followed (the backend writes locale-less paths such as /account/bookings). */
const internal = (link?: string) => (link && link.startsWith("/") && !link.startsWith("//") ? link : null);

export function Inbox({ items }: { items: InboxItem[] }) {
  const t = useTranslations("Account.notifications");
  const locale = useLocale();
  const { run, busy, error } = useAction();
  const unread = items.filter((item) => !item.read).length;

  const markRead = (id: number) =>
    run(async () => unwrap(await api.POST("/api/v1/notifications/{notification_id}/read/", { params: { path: { notification_id: id } } })));

  return (
    <div className="grid gap-4">
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {unread > 0 ? (
        <Button
          variant="outline"
          size="sm"
          loading={busy}
          className="w-fit "
          onClick={() => void run(async () => unwrap(await api.POST("/api/v1/notifications/read-all/")))}
        >
          {busy ? null : <CheckCheck aria-hidden />}
          {t("readAll")}
        </Button>
      ) : null}
      <ul className="grid gap-2">
        {items.map((item) => {
          const href = internal(item.link)?.replace(new RegExp(`^/${locale}(?=/)`), "");
          return (
            <li
              key={item.id}
              className={cn(
                "grid gap-1 rounded-xl border px-4 py-3",
                item.read ? "border-border bg-surface" : "border-accent/30 bg-accent/6",
              )}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="font-semibold">
                  {!item.read ? <span className="me-2 inline-block size-2 rounded-full bg-accent align-middle" aria-hidden /> : null}
                  {item.title}
                  {!item.read ? <span className="sr-only"> ({t("unread")})</span> : null}
                </p>
                <span className="text-xs text-muted-foreground">{item.when}</span>
              </div>
              <p className="text-sm text-muted-foreground">{item.body}</p>
              <div className="flex flex-wrap gap-3 pt-1 text-sm">
                {href ? (
                  <Link href={href} onClick={() => !item.read && void markRead(item.id)} className="font-medium text-accent-text hover:underline">
                    {t("open")}
                  </Link>
                ) : null}
                {!item.read ? (
                  <button type="button" disabled={busy} onClick={() => void markRead(item.id)} className="text-muted-foreground hover:text-foreground">
                    {t("markRead")}
                  </button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
