"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, KeyRound, LogIn } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Field, fieldIds } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Link } from "@/i18n/navigation";
import { isApiError } from "@/lib/api/errors";
import { afterSignIn, type Intent } from "@/lib/auth/claims";

import { authPost, commonErrorKey, enterSession } from "./auth-client";
import { FormAlert, FormHeading, PasswordInput } from "./parts";

export type LoginNotice = "expired" | "signedOut" | "verified" | "passwordSet" | null;

type LoginAnswer = { mfa_required?: true; challenge?: string };

export function LoginForm({
  next,
  intent,
  notice,
  email,
}: {
  next: string | null;
  intent: Intent | null;
  notice: LoginNotice;
  email?: string;
}) {
  const t = useTranslations("Auth");
  const locale = useLocale();
  const [challenge, setChallenge] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [unverified, setUnverified] = useState<string | null>(null);
  const [resent, setResent] = useState(false);
  const target = afterSignIn(next, intent);

  const schema = useMemo(
    () =>
      z.object({
        email: z.string().trim().min(1, t("errors.emailRequired")).pipe(z.email(t("errors.emailInvalid"))),
        password: z.string().min(1, t("errors.passwordRequired")),
      }),
    [t],
  );
  type Values = z.infer<typeof schema>;
  const {
    register,
    handleSubmit,
    setFocus,
    getValues,
    formState: { errors, isSubmitting, isSubmitSuccessful },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { email: email ?? "", password: "" } });

  const onSubmit = handleSubmit(async (values) => {
    setError(null);
    setUnverified(null);
    setResent(false);
    try {
      const { data } = await authPost<LoginAnswer>("/api/auth/login", values);
      if (data?.mfa_required && data.challenge) {
        setChallenge(data.challenge);
        return;
      }
      enterSession(locale, target);
    } catch (failure) {
      const code = isApiError(failure) ? failure.code : "";
      if (code === "email_not_verified") setUnverified(values.email);
      else if (code === "authentication_failed") setError(t("errors.invalidCredentials"));
      else if (code === "access_denied") setError(t("errors.inactive"));
      else setError(t(`errors.${commonErrorKey(failure)}`));
      setFocus("password");
      throw failure; // keeps isSubmitSuccessful false
    }
  });

  const resend = async () => {
    try {
      await authPost("/api/auth/resend-verification", { email: unverified ?? getValues("email") });
    } finally {
      setResent(true);
    }
  };

  if (challenge) {
    return (
      <MfaStep
        challenge={challenge}
        onBack={() => {
          setChallenge(null);
          setError(null);
        }}
        onDone={() => enterSession(locale, target)}
      />
    );
  }

  const noticeText =
    notice === "expired"
      ? t("login.expired")
      : notice === "signedOut"
        ? t("login.signedOut")
        : notice === "verified"
          ? t("login.verified")
          : notice === "passwordSet"
            ? t("login.passwordSet")
            : intent
              ? t(`login.intent.${intent}`)
              : null;
  // Busy until the next page has loaded (no double submit); not when the answer was an MFA challenge.
  const busy = isSubmitting || (isSubmitSuccessful && !challenge);
  const carry = { next: next ?? undefined, intent: intent ?? undefined };

  return (
    <div className="grid gap-8">
      <FormHeading title={t("login.title")} subtitle={t("login.subtitle")} />

      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {unverified ? (
        <FormAlert
          tone={resent ? "success" : "info"}
          action={
            resent ? null : (
              <button type="button" onClick={() => void resend()} className="w-fit font-medium text-accent-text underline-offset-4 hover:underline">
                {t("login.resend")}
              </button>
            )
          }
        >
          {resent ? t("login.resent") : t("login.notVerified")}
        </FormAlert>
      ) : null}
      {noticeText && !error && !unverified ? (
        <FormAlert tone={notice === "verified" || notice === "passwordSet" ? "success" : "info"}>{noticeText}</FormAlert>
      ) : null}

      <form noValidate onSubmit={(event) => void onSubmit(event).catch(() => {})} className="grid gap-5">
        <Field name="email" label={t("fields.email")} error={errors.email?.message}>
          <Input
            {...fieldIds("email", { error: errors.email })}
            {...register("email")}
            type="email"
            dir="ltr"
            autoComplete="username"
            inputMode="email"
            autoFocus={!email}
            className="text-start"
          />
        </Field>

        <Field name="password" label={t("fields.password")} error={errors.password?.message}>
          <PasswordInput
            {...fieldIds("password", { error: errors.password })}
            {...register("password")}
            autoComplete="current-password"
            autoFocus={Boolean(email)}
          />
        </Field>

        <div className="-mt-2 flex justify-end">
          <Link href="/forgot-password" className="text-sm font-medium text-accent-text underline-offset-4 hover:underline">
            {t("login.forgot")}
          </Link>
        </div>

        <Button type="submit" variant="accent" size="lg" loading={busy} className="w-full ">
          {busy ? null : <LogIn aria-hidden className="rtl:-scale-x-100" />}
          {busy ? t("login.submitting") : t("login.submit")}
        </Button>
      </form>

      <p className="text-sm text-muted-foreground">
        {t("login.noAccount")}{" "}
        <Link href={{ pathname: "/register", query: carry }} className="font-medium text-accent-text underline-offset-4 hover:underline">
          {t("login.register")}
        </Link>
      </p>
    </div>
  );
}

function MfaStep({ challenge, onBack, onDone }: { challenge: string; onBack: () => void; onDone: () => void }) {
  const t = useTranslations("Auth");
  const [error, setError] = useState<string | null>(null);
  const schema = useMemo(() => z.object({ code: z.string().trim().min(1, t("errors.codeRequired")).max(20) }), [t]);
  const {
    register,
    handleSubmit,
    setFocus,
    formState: { errors, isSubmitting, isSubmitSuccessful },
  } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema), defaultValues: { code: "" } });

  const onSubmit = handleSubmit(async ({ code }) => {
    setError(null);
    try {
      await authPost("/api/auth/login/mfa", { challenge, code });
      onDone();
    } catch (failure) {
      const message = isApiError(failure) ? failure.message : "";
      setError(
        isApiError(failure) && failure.code === "authentication_failed"
          ? message.toLowerCase().includes("expired")
            ? t("errors.challengeExpired")
            : t("errors.wrongCode")
          : t(`errors.${commonErrorKey(failure)}`),
      );
      setFocus("code");
      throw failure;
    }
  });
  const busy = isSubmitting || isSubmitSuccessful;

  return (
    <div className="grid gap-8">
      <FormHeading title={t("mfa.title")} subtitle={t("mfa.subtitle")} />
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      <form noValidate onSubmit={(event) => void onSubmit(event).catch(() => {})} className="grid gap-5">
        <Field name="code" label={t("fields.code")} error={errors.code?.message}>
          <Input
            {...fieldIds("code", { error: errors.code })}
            {...register("code")}
            dir="ltr"
            autoComplete="one-time-code"
            inputMode="numeric"
            autoFocus
            className="text-center font-mono text-lg tracking-[0.4em]"
          />
        </Field>
        <Button type="submit" variant="accent" size="lg" loading={busy} className="w-full ">
          {busy ? null : <KeyRound aria-hidden />}
          {t("mfa.submit")}
        </Button>
      </form>
      <button type="button" onClick={onBack} className="inline-flex w-fit items-center gap-2 text-sm font-medium text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4 rtl:-scale-x-100" aria-hidden />
        {t("mfa.back")}
      </button>
    </div>
  );
}
