import { notFound } from "next/navigation";

import { BrandMark } from "@/components/site/brand-mark";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type LocaleParams, resolveLocale } from "@/i18n/params";

/** Development-only style guide: every token and primitive in both themes (toggle with the headlamp). */
export default async function StylePage(props: LocaleParams) {
  if (process.env.NODE_ENV === "production") notFound();
  await resolveLocale(props);

  const colors = [
    "background", "surface", "surface-2", "foreground", "muted-foreground", "border", "border-strong",
    "primary", "accent", "accent-text", "ring", "success", "destructive", "info",
  ];
  const swatch: Record<string, string> = {
    background: "bg-background", surface: "bg-surface", "surface-2": "bg-surface-2", foreground: "bg-foreground",
    "muted-foreground": "bg-muted-foreground", border: "bg-border", "border-strong": "bg-border-strong",
    primary: "bg-primary", accent: "bg-accent", "accent-text": "bg-accent-text", ring: "bg-ring",
    success: "bg-success", destructive: "bg-destructive", info: "bg-info",
  };

  return (
    <main id="main" className="mx-auto max-w-6xl px-5 pb-10 pt-32 sm:px-8">
      <h1 className="text-4xl font-semibold">Style guide · دليل التصميم</h1>
      <p className="mt-2 text-muted-foreground">Identity B — Graphite &amp; Rosso. Dev only.</p>

      <section className="mt-12">
        <h2 className="text-2xl">Colors</h2>
        <ul className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
          {colors.map((name) => (
            <li key={name} className="overflow-hidden rounded-lg border border-border bg-surface">
              <div className={`h-16 ${swatch[name]}`} />
              <p className="px-3 py-2 font-mono text-xs">{name}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-12 grid gap-3">
        <h2 className="text-2xl">Type</h2>
        <p className="font-display text-6xl font-semibold">الفخامة تبدأ من هنا</p>
        <p lang="en" className="font-display text-5xl font-semibold">Luxury, inspected.</p>
        <p className="text-xl">نص أساسي بحجم كبير — Body large 20px</p>
        <p>نص أساسي — Body 16px, line-height 1.6. أرقام لاتينية: 33,500 USD · 91</p>
        <p className="text-sm text-muted-foreground">نص ثانوي — Secondary 14px</p>
      </section>

      <section className="mt-12">
        <h2 className="text-2xl">Buttons &amp; fields</h2>
        <div className="mt-5 flex flex-wrap gap-3">
          <Button variant="accent">احجز تجربة قيادة</Button>
          <Button>تصفّح السيارات</Button>
          <Button variant="outline">قيّم سيارتك</Button>
          <Button variant="secondary">ثانوي</Button>
          <Button variant="ghost">شفاف</Button>
          <Button variant="accent" aria-busy disabled>
            جارٍ الحفظ
          </Button>
        </div>
        <div className="mt-5 flex max-w-md flex-wrap gap-3">
          <Input placeholder="ابحث عن ماركة أو موديل" />
        </div>
        <div className="mt-5 flex flex-wrap gap-2">
          <Badge variant="accent">جديد</Badge>
          <Badge variant="neutral">مستعملة</Badge>
          <Badge variant="outline">هايبرد</Badge>
        </div>
      </section>

      <section className="mt-12">
        <h2 className="text-2xl">Brand</h2>
        <div className="mt-5 flex items-center gap-8">
          <BrandMark className="h-16" animated />
          <BrandMark className="h-10" />
        </div>
      </section>
    </main>
  );
}
