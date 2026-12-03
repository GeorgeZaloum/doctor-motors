"use client";

import { ThemeProvider } from "next-themes";
import { Direction } from "radix-ui";
import type { ReactNode } from "react";

import { ThemeSync } from "@/lib/theme/use-theme-switch";

/**
 * Providers every page needs (theme, direction). Data fetching and toasts live in
 * `WorkspaceProviders`, mounted only by pages that use them, so the landing page never loads them.
 */
export function AppProviders({ children, dir }: { children: ReactNode; dir: "rtl" | "ltr" }) {
  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange={false}>
      <Direction.Provider dir={dir}>
        <ThemeSync />
        {children}
      </Direction.Provider>
    </ThemeProvider>
  );
}
