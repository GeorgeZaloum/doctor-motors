/**
 * Branch-local wall-clock helpers. The backend runs in one business time zone (settings.TIME_ZONE) and
 * reads naive date-times in it, so the browser builds "YYYY-MM-DDTHH:MM:00" strings in that zone
 * whatever the visitor's own clock says.
 */
export const BUSINESS_TZ = process.env.NEXT_PUBLIC_TIME_ZONE ?? "Asia/Damascus";

export interface OpeningHours {
  weekday: number; // 0 = Monday (Python)
  opens: string; // "09:00:00"
  closes: string;
}

const pad = (value: number) => String(value).padStart(2, "0");

/** Today's date and minutes since midnight in the business time zone. */
export function businessNow(): { date: string; minutes: number } {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: BUSINESS_TZ,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(new Date())
      .map((part) => [part.type, part.value]),
  );
  return { date: `${parts.year}-${parts.month}-${parts.day}`, minutes: Number(parts.hour) * 60 + Number(parts.minute) };
}

export function addDays(date: string, days: number): string {
  const value = new Date(`${date}T12:00:00Z`);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

/** Python weekday (0 = Monday) of a calendar date. */
export const pythonWeekday = (date: string) => (new Date(`${date}T12:00:00Z`).getUTCDay() + 6) % 7;

const toMinutes = (time: string) => {
  const [h, m] = time.split(":").map(Number);
  return h * 60 + m;
};

export const hhmm = (minutes: number) => `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;

/**
 * Start times on `date` where a slot of `length` minutes fits inside opening hours, every `step` minutes,
 * not earlier than `notBefore` minutes on that day.
 */
export function slotsFor(date: string, hours: OpeningHours[], { length, step = 30, notBefore = 0 }: { length: number; step?: number; notBefore?: number }) {
  const day = hours.find((row) => row.weekday === pythonWeekday(date));
  if (!day) return [];
  const out: string[] = [];
  for (let start = toMinutes(day.opens); start + length <= toMinutes(day.closes); start += step) {
    if (start >= notBefore) out.push(hhmm(start));
  }
  return out;
}

export const isOpenDay = (date: string, hours: OpeningHours[]) => hours.some((row) => row.weekday === pythonWeekday(date));
