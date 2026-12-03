import { getMessages } from "next-intl/server";

type AllMessages = Awaited<ReturnType<typeof getMessages>>;
type Namespace = keyof AllMessages & string;

/** Namespaces used by client components on every page (navbar, switchers, footer). */
const BASE: Namespace[] = ["Common", "Locale", "Theme", "Meta", "Nav", "Footer"];

/** Messages serialized into the page for client components; server components read every message on the server. */
export async function clientMessages(...extra: Namespace[]) {
  const all = await getMessages();
  return Object.fromEntries([...BASE, ...extra].map((ns) => [ns, all[ns]])) as Partial<AllMessages>;
}
