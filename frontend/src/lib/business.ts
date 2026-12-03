/**
 * Business numbers the pages explain to customers before the backend answers. They mirror
 * backend/config/settings.py; the backend stays the authority (it computes every real amount).
 */
export const CURRENCY = process.env.NEXT_PUBLIC_CURRENCY ?? "USD";
export const RESERVATION_DEPOSIT = 500;
export const RESERVATION_PAY_MINUTES = 30;
export const RESERVATION_HOLD_HOURS = 48;
export const TEST_DRIVE_MINUTES = 30;
export const RENTAL_FREE_CANCEL_HOURS = 24;
export const RENTAL_MAX_DAYS = 90;
export const ACQUISITION_OFFER_HOURS = 72;
