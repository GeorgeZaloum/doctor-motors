import { Alexandria, Archivo, IBM_Plex_Sans_Arabic } from "next/font/google";

// Type: Alexandria (Arabic headings, modern geometric) and IBM Plex Sans Arabic (Arabic text) for Arabic;
// Archivo, a grotesque with an automotive feel, for English headings and text. Only the weights used.

export const alexandria = Alexandria({
  subsets: ["arabic", "latin"],
  weight: ["500", "600", "700"],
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
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-latin",
  display: "swap",
});

export const fontVariables = `${alexandria.variable} ${plexArabic.variable} ${archivo.variable}`;
