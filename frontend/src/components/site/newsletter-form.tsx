"use client";

import { Check, Send } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

/** UI only for now: the subscription backend arrives with the notifications work. */
export function NewsletterForm() {
  const t = useTranslations("Footer");
  const [done, setDone] = useState(false);
  return (
    <form
      className="mt-4 flex gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        setDone(true);
      }}
    >
      <label htmlFor="newsletter-email" className="sr-only">
        {t("email")}
      </label>
      <Input
        id="newsletter-email"
        type="email"
        required
        autoComplete="email"
        placeholder={t("email")}
        className="h-11 rounded-full bg-surface ps-5"
        disabled={done}
      />
      <Button type="submit" variant="accent" className="px-5" disabled={done} aria-label={t("subscribe")}>
        {done ? <Check aria-hidden /> : <Send aria-hidden className="rtl:-scale-x-100" />}
      </Button>
    </form>
  );
}
