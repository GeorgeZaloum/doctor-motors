"use client";

import { useTranslations } from "next-intl";
import { useCallback } from "react";

import { isApiError, NETWORK_ERROR_CODE } from "./errors";

/**
 * Backend rule messages are English sentences with a generic code (`rule_violation`, `conflict`), so the
 * sentence itself is the stable key. Each one a customer can meet maps to a translated text under
 * `Errors.known`; anything else falls back to a text chosen by status.
 */
const KNOWN = {
  "Book at least an hour ahead.": "hourAhead",
  "The branch is closed at that time.": "branchClosed",
  "You already have test drives booked.": "tooManyDrives",
  "This car is already booked at that time.": "slotTaken",
  "This test drive is over.": "driveOver",
  "You already have a car reserved.": "alreadyReserved",
  "This car is not available for this.": "carUnavailable",
  "This reservation is already closed.": "reservationClosed",
  "The contract changed since you read it. Read it again.": "contractChanged",
  "This contract is not waiting for a signature.": "notAwaitingSignature",
  "The car is already booked for part of that time.": "rentalOverlap",
  "This car cannot be booked.": "cannotBook",
  "The pickup branch is closed at that time.": "pickupClosed",
  "The return branch is closed at that time.": "returnClosed",
  "The return is after the pickup, and the pickup is not in the past.": "badTimes",
  "The car is picked up where it is parked.": "pickupWhereParked",
  "Only a booking that has not started can be cancelled.": "bookingStarted",
  "The customer has not entered a driving license yet.": "noLicense",
  "The driving license has expired.": "licenseExpired",
  "Check the customer's driving license first.": "licenseUnchecked",
  "Ask the customer to upload a photo of the license first.": "licensePhoto",
  "You already have several requests open. Finish or cancel one first.": "tooManyRequests",
  "This request can no longer be cancelled.": "requestLocked",
  "This request is closed.": "requestClosed",
  "There is no open offer.": "noOffer",
  "This offer has expired. Ask for a new one.": "offerExpired",
  "Too many documents. Delete an old one first.": "tooManyDocuments",
  "The date of birth cannot be in the future.": "birthFuture",
} as const;

export type KnownError = (typeof KNOWN)[keyof typeof KNOWN];

export function useErrorText() {
  const t = useTranslations("Errors");
  return useCallback(
    (error: unknown): string => {
      if (!isApiError(error)) return t("generic");
      const known = (KNOWN as Record<string, KnownError>)[error.message];
      if (known) return t(`known.${known}`);
      if (error.code === NETWORK_ERROR_CODE || error.status === 0 || error.status >= 500) return t("network");
      if (error.status === 429 || error.code === "throttled") return t("throttled");
      if (error.status === 404) return t("notFound");
      if (error.status === 409) return t("conflict");
      if (error.status === 401) return t("signedOut");
      return t("generic");
    },
    [t],
  );
}
