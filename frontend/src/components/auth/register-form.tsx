"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { MailCheck, UserPlus } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Field, fieldIds } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Link } from "@/i18n/navigation";
import { isApiError } from "@/lib/api/errors";
import type { Intent } from "@/lib/auth/claims";

import { authPost, commonErrorKey, isWeakPassword } from "./auth-client";
import { FormAlert, FormHeading, isolate, PasswordInput } from "./parts";

const MIN_PASSWORD = 10; // AUTH_PASSWORD_VALIDATORS in backend/config/settings.py

export function RegisterForm({ next, intent }: { next: string | null; intent: Intent | null }) {
  const t = useTranslations("Auth");
  const locale = useLocale();
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);

  const schema = useMemo(
    () =>
      z.object({
        full_name: z.string().trim().min(2, t("errors.nameRequired")).max(150),
        email: z.string().trim().min(1, t("errors.emailRequired")).pipe(z.email(t("errors.emailInvalid"))),
        phone: z.string().trim().max(32),
        password: z.string().min(MIN_PASSWORD, t("errors.passwordShort")).max(128),
      }),
    [t],
  );
  type Values = z.infer<typeof schema>;
  const {
    register,
    handleSubmit,
    setError: setFieldError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { full_name: "", email: "", phone: "", password: "" } });

  const onSubmit = handleSubmit(async (values) => {
    setError(null);
    try {
      await authPost("/api/auth/signup", { ...values, preferred_language: locale });
      setSentTo(values.email);
    } catch (failure) {
      if (isWeakPassword(failure)) {
        setFieldError("password", { message: t("errors.passwordWeak") }, { shouldFocus: true });
        return;
      }
      if (isApiError(failure) && failure.status === 400 && failure.fieldErrors().email) {
        setFieldError("email", { message: t("errors.emailInvalid") }, { shouldFocus: true });
        return;
      }
      setError(t(`errors.${commonErrorKey(failure)}`));
    }
  });

  if (sentTo) return <SentPanel email={sentTo} />;

  return (
    <div className="grid gap-8">
      <FormHeading title={t("register.title")} subtitle={t("register.subtitle")} />
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}

      <form noValidate onSubmit={(event) => void onSubmit(event)} className="grid gap-5">
        <Field name="full_name" label={t("fields.fullName")} error={errors.full_name?.message}>
          <Input {...fieldIds("full_name", { error: errors.full_name })} {...register("full_name")} autoComplete="name" autoFocus />
        </Field>
        <Field name="email" label={t("fields.email")} error={errors.email?.message}>
          <Input
            {...fieldIds("email", { error: errors.email })}
            {...register("email")}
            type="email"
            dir="ltr"
            autoComplete="email"
            inputMode="email"
            className="text-start"
          />
        </Field>
        <Field name="phone" label={t("fields.phone")} optionalLabel={t("fields.optional")} error={errors.phone?.message}>
          <Input
            {...fieldIds("phone", { error: errors.phone })}
            {...register("phone")}
            type="tel"
            dir="ltr"
            autoComplete="tel"
            inputMode="tel"
            className="text-start"
          />
        </Field>
        <Field name="password" label={t("fields.password")} help={t("register.passwordHelp")} error={errors.password?.message}>
          <PasswordInput
            {...fieldIds("password", { error: errors.password, help: true })}
            {...register("password")}
            autoComplete="new-password"
          />
        </Field>

        <Button type="submit" variant="accent" size="lg" loading={isSubmitting} className="mt-1 w-full ">
          {isSubmitting ? null : <UserPlus aria-hidden />}
          {isSubmitting ? t("register.submitting") : t("register.submit")}
        </Button>
        <p className="text-xs text-muted-foreground">{t("register.terms")}</p>
      </form>

      <p className="text-sm text-muted-foreground">
        {t("register.haveAccount")}{" "}
        <Link
          href={{ pathname: "/login", query: { next: next ?? undefined, intent: intent ?? undefined } }}
          className="font-medium text-accent-text underline-offset-4 hover:underline"
        >
          {t("register.login")}
        </Link>
      </p>
    </div>
  );
}

function SentPanel({ email }: { email: string }) {
  const t = useTranslations("Auth");
  const [resent, setResent] = useState(false);
  const [busy, setBusy] = useState(false);
  const resend = async () => {
    setBusy(true);
    try {
      await authPost("/api/auth/resend-verification", { email });
    } catch {
      // The answer is the same either way (no account enumeration); only throttling can fail here.
    } finally {
      setBusy(false);
      setResent(true);
    }
  };
  return (
    <div className="grid gap-8" aria-live="polite">
      <span className="grid size-16 place-items-center rounded-2xl bg-accent/12 text-accent-text">
        <MailCheck className="size-8" aria-hidden />
      </span>
      <FormHeading title={t("register.sentTitle")} subtitle={t("register.sentBody", { email: isolate(email) })} />
      <p className="text-sm text-muted-foreground">{t("register.sentHint")}</p>
      {resent ? (
        <FormAlert tone="success">{t("register.resent")}</FormAlert>
      ) : (
        <Button type="button" variant="outline" size="lg" loading={busy} onClick={() => void resend()} className="w-full">
          {t("register.resend")}
        </Button>
      )}
      <Link href={{ pathname: "/login", query: { email } }} className="text-sm font-medium text-accent-text underline-offset-4 hover:underline">
        {t("verify.toLogin")}
      </Link>
    </div>
  );
}
