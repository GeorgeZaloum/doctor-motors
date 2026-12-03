"use client";

/**
 * The steps that start from an emailed link (confirm the email, choose a password) and the request for a
 * reset link. Links are confirmed with a click, not on page load: mail scanners that open links would
 * otherwise use them up before the person does.
 */
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, MailCheck, MailQuestion, ShieldCheck } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button, buttonVariants } from "@/components/ui/button";
import { Field, fieldIds } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Link } from "@/i18n/navigation";
import { hardNavigate } from "@/lib/hard-navigate";
import { cn } from "@/lib/utils";

import { authPost, commonErrorKey, isDeadLink, isWeakPassword } from "./auth-client";
import { FormAlert, FormHeading, isolate, PasswordInput } from "./parts";

const linkLink = "font-medium text-accent-text underline-offset-4 hover:underline";

export function VerifyEmail({ token }: { token: string | null }) {
  const t = useTranslations("Auth");
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  const [error, setError] = useState<string | null>(token ? null : t("verify.missing"));
  const [email, setEmail] = useState<string | null>(null);

  const confirm = async () => {
    setState("busy");
    setError(null);
    try {
      const { data } = await authPost<{ email: string } | null>("/api/auth/verify-email", { token });
      setEmail(data?.email ?? null);
      setState("done");
    } catch (failure) {
      setError(isDeadLink(failure) ? t("verify.invalid") : t(`errors.${commonErrorKey(failure)}`));
      setState("idle");
    }
  };

  if (state === "done") {
    return (
      <div className="grid gap-8" aria-live="polite">
        <Badge icon={ShieldCheck} />
        <FormHeading title={t("verify.doneTitle")} subtitle={t("verify.doneBody")} />
        <Link
          href={{ pathname: "/login", query: { verified: 1, email: email ?? undefined } }}
          className={cn(buttonVariants({ variant: "accent", size: "lg" }), "w-full ")}
        >
          {t("verify.toLogin")}
        </Link>
      </div>
    );
  }

  return (
    <div className="grid gap-8">
      <Badge icon={MailCheck} />
      <FormHeading title={t("verify.title")} subtitle={t("verify.subtitle")} />
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {token ? (
        <Button variant="accent" size="lg" loading={state === "busy"} onClick={() => void confirm()} className="w-full">
          {state === "busy" ? t("verify.submitting") : t("verify.submit")}
        </Button>
      ) : null}
      <Link href="/login" className={cn(linkLink, "text-sm")}>
        {t("verify.toLogin")}
      </Link>
    </div>
  );
}

export function ForgotPasswordForm() {
  const t = useTranslations("Auth");
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const schema = useMemo(
    () => z.object({ email: z.string().trim().min(1, t("errors.emailRequired")).pipe(z.email(t("errors.emailInvalid"))) }),
    [t],
  );
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema), defaultValues: { email: "" } });

  const onSubmit = handleSubmit(async ({ email }) => {
    setError(null);
    try {
      await authPost("/api/auth/password-reset", { email });
      setSentTo(email);
    } catch (failure) {
      setError(t(`errors.${commonErrorKey(failure)}`));
    }
  });

  if (sentTo) {
    return (
      <div className="grid gap-8" aria-live="polite">
        <Badge icon={MailCheck} />
        <FormHeading title={t("forgot.sentTitle")} subtitle={t("forgot.sentBody", { email: isolate(sentTo) })} />
        <BackToLogin />
      </div>
    );
  }

  return (
    <div className="grid gap-8">
      <Badge icon={MailQuestion} />
      <FormHeading title={t("forgot.title")} subtitle={t("forgot.subtitle")} />
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      <form noValidate onSubmit={(event) => void onSubmit(event)} className="grid gap-5">
        <Field name="email" label={t("fields.email")} error={errors.email?.message}>
          <Input
            {...fieldIds("email", { error: errors.email })}
            {...register("email")}
            type="email"
            dir="ltr"
            autoComplete="email"
            inputMode="email"
            autoFocus
            className="text-start"
          />
        </Field>
        <Button type="submit" variant="accent" size="lg" loading={isSubmitting} className="w-full ">
          {isSubmitting ? t("forgot.submitting") : t("forgot.submit")}
        </Button>
      </form>
      <BackToLogin />
    </div>
  );
}

/** Choose a password from a reset link or a staff / walk-in invitation. */
export function SetPasswordForm({ token, mode }: { token: string | null; mode: "reset" | "invite" }) {
  const t = useTranslations("Auth");
  const locale = useLocale();
  const [error, setError] = useState<string | null>(token ? null : t("setPassword.invalid"));
  const [dead, setDead] = useState(!token);
  const schema = useMemo(
    () =>
      z
        .object({
          password: z.string().min(10, t("errors.passwordShort")).max(128),
          confirm: z.string(),
        })
        .refine((values) => values.password === values.confirm, { path: ["confirm"], message: t("errors.passwordMismatch") }),
    [t],
  );
  const {
    register,
    handleSubmit,
    setError: setFieldError,
    formState: { errors, isSubmitting, isSubmitSuccessful },
  } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema), defaultValues: { password: "", confirm: "" } });

  const onSubmit = handleSubmit(async ({ password }) => {
    setError(null);
    try {
      const { data } = await authPost<{ email: string } | null>("/api/auth/password-set", { token, password });
      const query = new URLSearchParams({ password_set: "1", ...(data?.email ? { email: data.email } : {}) });
      hardNavigate(`/${locale}/login?${query}`);
    } catch (failure) {
      if (isWeakPassword(failure)) {
        setFieldError("password", { message: t("errors.passwordWeak") }, { shouldFocus: true });
      } else if (isDeadLink(failure)) {
        setDead(true);
        setError(t("setPassword.invalid"));
      } else {
        setError(t(`errors.${commonErrorKey(failure)}`));
      }
      throw failure;
    }
  });
  const busy = isSubmitting || isSubmitSuccessful;

  return (
    <div className="grid gap-8">
      <Badge icon={ShieldCheck} />
      <FormHeading
        title={mode === "invite" ? t("setPassword.inviteTitle") : t("setPassword.resetTitle")}
        subtitle={mode === "invite" ? t("setPassword.inviteSubtitle") : t("setPassword.resetSubtitle")}
      />
      {error ? (
        <FormAlert
          tone="error"
          action={
            dead ? (
              <Link href="/forgot-password" className={linkLink}>
                {t("setPassword.again")}
              </Link>
            ) : null
          }
        >
          {error}
        </FormAlert>
      ) : null}
      {dead ? null : (
        <form noValidate onSubmit={(event) => void onSubmit(event).catch(() => {})} className="grid gap-5">
          <Field name="password" label={t("fields.newPassword")} help={t("register.passwordHelp")} error={errors.password?.message}>
            <PasswordInput
              {...fieldIds("password", { error: errors.password, help: true })}
              {...register("password")}
              autoComplete="new-password"
              autoFocus
            />
          </Field>
          <Field name="confirm" label={t("fields.confirmPassword")} error={errors.confirm?.message}>
            <PasswordInput {...fieldIds("confirm", { error: errors.confirm })} {...register("confirm")} autoComplete="new-password" />
          </Field>
          <Button type="submit" variant="accent" size="lg" loading={busy} className="w-full ">
            {busy ? t("setPassword.submitting") : t("setPassword.submit")}
          </Button>
        </form>
      )}
      <BackToLogin />
    </div>
  );
}

function BackToLogin() {
  const t = useTranslations("Auth");
  return (
    <Link href="/login" className="inline-flex w-fit items-center gap-2 text-sm font-medium text-muted-foreground hover:text-foreground">
      <ArrowLeft className="size-4 rtl:-scale-x-100" aria-hidden />
      {t("forgot.back")}
    </Link>
  );
}

function Badge({ icon: Icon }: { icon: typeof MailCheck }) {
  return (
    <span className="grid size-14 place-items-center rounded-2xl bg-accent/12 text-accent-text">
      <Icon className="size-7" aria-hidden />
    </span>
  );
}
