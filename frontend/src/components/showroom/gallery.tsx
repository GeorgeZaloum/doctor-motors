"use client";

import { ChevronLeft, ChevronRight, Expand } from "lucide-react";
import Image from "next/image";
import { useLocale, useTranslations } from "next-intl";
import { type KeyboardEvent, type TouchEvent, useRef, useState } from "react";

import { BrandMark } from "@/components/site/brand-mark";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

export interface GalleryPhoto {
  id: number;
  url: string;
  caption?: string;
}

/**
 * The car's photos: a large picture with thumbnails under it, and a full-screen viewer (arrow keys, swipe,
 * counter). In Arabic "next" points left, as the page reads.
 */
export function Gallery({ photos, name }: { photos: GalleryPhoto[]; name: string }) {
  const t = useTranslations("Car.gallery");
  const rtl = useLocale() === "ar";
  const [index, setIndex] = useState(0);
  const [open, setOpen] = useState(false);
  const touch = useRef<number | null>(null);
  const count = photos.length;

  if (count === 0) {
    return (
      <div className="grid aspect-[16/10] place-items-center rounded-[var(--radius-xl)] border border-border bg-surface-2 text-muted-foreground">
        <div className="grid place-items-center gap-3">
          <BrandMark className="h-8 opacity-40" />
          <p className="text-sm">{t("none")}</p>
        </div>
      </div>
    );
  }

  const go = (step: number) => setIndex((current) => (current + step + count) % count);
  const photo = photos[index];
  const alt = (i: number) => photos[i].caption || t("photoOf", { name, n: i + 1, count });

  const onKey = (event: KeyboardEvent) => {
    if (event.key === "ArrowRight") go(rtl ? -1 : 1);
    if (event.key === "ArrowLeft") go(rtl ? 1 : -1);
  };
  const onTouchStart = (event: TouchEvent) => (touch.current = event.touches[0].clientX);
  const onTouchEnd = (event: TouchEvent) => {
    if (touch.current === null) return;
    const dx = event.changedTouches[0].clientX - touch.current;
    touch.current = null;
    if (Math.abs(dx) > 40) go((dx < 0 ? 1 : -1) * (rtl ? -1 : 1));
  };

  const arrows = (big: boolean) =>
    count > 1 && (
      <>
        <button type="button" onClick={() => go(-1)} aria-label={t("prev")} className={arrowClass(big, "start-3")}>
          <ChevronLeft aria-hidden className="size-5 rtl:-scale-x-100" />
        </button>
        <button type="button" onClick={() => go(1)} aria-label={t("next")} className={arrowClass(big, "end-3")}>
          <ChevronRight aria-hidden className="size-5 rtl:-scale-x-100" />
        </button>
      </>
    );

  return (
    <div>
      <div
        className="group relative aspect-[16/10] overflow-hidden rounded-[var(--radius-xl)] bg-surface-2"
        onKeyDown={onKey}
        onTouchStart={onTouchStart}
        onTouchEnd={onTouchEnd}
      >
        <button type="button" onClick={() => setOpen(true)} className="absolute inset-0 cursor-zoom-in" aria-label={t("open")}>
          <Image src={photo.url} alt={alt(index)} fill priority sizes="(min-width: 1024px) 60vw, 100vw" className="object-cover" />
        </button>
        {arrows(false)}
        <span className="pointer-events-none absolute bottom-3 end-3 flex items-center gap-1.5 rounded-full bg-black/55 px-3 py-1 text-xs text-white backdrop-blur">
          <Expand aria-hidden className="size-3.5" />
          {index + 1} / {count}
        </span>
      </div>

      {count > 1 && (
        <ul className="mt-3 flex gap-2 overflow-x-auto pb-1" aria-label={t("thumbs")}>
          {photos.map((p, i) => (
            <li key={p.id} className="shrink-0">
              <button
                type="button"
                onClick={() => setIndex(i)}
                aria-label={alt(i)}
                aria-current={i === index}
                className={cn(
                  "relative block h-16 w-24 overflow-hidden rounded-[var(--radius-md)] ring-offset-2 ring-offset-background transition",
                  i === index ? "ring-2 ring-accent" : "opacity-70 hover:opacity-100",
                )}
              >
                <Image src={p.url} alt="" fill sizes="96px" className="object-cover" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-[min(96vw,1400px)] border-0 bg-black p-0 text-white sm:rounded-[var(--radius-xl)] [&>button]:text-white [&>button]:hover:bg-white/15" closeLabel={t("close")} onKeyDown={onKey}>
          <DialogTitle className="sr-only">{name}</DialogTitle>
          <div className="relative aspect-[16/10] w-full" onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
            <Image src={photo.url} alt={alt(index)} fill sizes="96vw" className="object-contain" />
            {arrows(true)}
          </div>
          <p className="px-5 pb-4 text-center text-sm text-white/70" aria-live="polite">
            {t("counter", { n: index + 1, count })}
          </p>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function arrowClass(big: boolean, side: string) {
  return cn(
    "absolute top-1/2 grid -translate-y-1/2 place-items-center rounded-full bg-black/50 text-white backdrop-blur transition hover:bg-black/70 focus-visible:outline-2 focus-visible:outline-white",
    big ? "size-12" : "size-10 opacity-0 group-hover:opacity-100 focus-visible:opacity-100 pointer-coarse:opacity-100",
    side,
  );
}
