"use client";

import { FileSignature } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { FormAlert } from "@/components/auth/parts";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";

import { useAction } from "./use-action";

/**
 * Read and sign the sale contract. The signature is bound to the exact text shown: its SHA-256 (from the
 * backend) is sent back, so a contract changed in the meantime is refused and must be read again.
 */
export function ContractSign({ dealId, text, sha256 }: { dealId: number; text: string; sha256: string }) {
  const t = useTranslations("Account.purchases");
  const tCommon = useTranslations("Common");
  const [open, setOpen] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const { run, busy, error } = useAction();

  const sign = async () => {
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/sales/me/deals/{deal_id}/sign/", { params: { path: { deal_id: dealId } }, body: { contract_sha256: sha256 } })),
    );
    if (done) setOpen(false);
  };

  return (
    <>
      <Button size="sm" variant="accent" onClick={() => setOpen(true)}>
        <FileSignature aria-hidden />
        {t("readSign")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-2xl" closeLabel={tCommon("close")}>
          <DialogHeader>
            <DialogTitle className="font-display text-2xl">{t("contractTitle")}</DialogTitle>
            <DialogDescription>{t("contractHint")}</DialogDescription>
          </DialogHeader>
          <div
            tabIndex={0}
            className="max-h-[50dvh] overflow-y-auto whitespace-pre-wrap rounded-xl border border-border bg-surface-2 p-4 text-sm leading-relaxed"
          >
            {text}
          </div>
          <label className="flex cursor-pointer items-start gap-3 text-sm">
            <input type="checkbox" checked={agreed} onChange={(event) => setAgreed(event.target.checked)} className="mt-0.5 size-5 accent-[var(--color-accent)]" />
            {t("agree")}
          </label>
          {error ? <FormAlert tone="error">{error}</FormAlert> : null}
          <Button variant="accent" size="lg" disabled={!agreed} loading={busy} onClick={() => void sign()}>
            {t("sign")}
          </Button>
        </DialogContent>
      </Dialog>
    </>
  );
}
