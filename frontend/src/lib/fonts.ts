import { Alexandria, Archivo, IBM_Plex_Sans_Arabic } from "next/font/google";

// Type: Alexandria (Arabic headings, modern geometric) and IBM Plex Sans Arabic (Arabic text) for Arabic;
// Archivo, a grotesque with an automotive feel, for English headings and text. Alexandria and Archivo are
// variable fonts: one file per script covers every weight (fewer files before the headings settle - LCP).
// IBM Plex Sans Arabic has no variable version, so it lists only the weights used.

export const alexandria = Alexandria({
  subsets: ["arabic", "latin"],
  variable: "--font-ar-display",
  display: "swap",
});

export const plexArabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-ar-text",
  display: "swap",
});

export const archivo = Archivo({
  subsets: ["latin"],
  variable: "--font-latin",
  display: "swap",
});

export const fontVariables = `${alexandria.variable} ${plexArabic.variable} ${archivo.variable}`;
