import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8010";

/**
 * Security headers on every page. The CSP limits only what cannot break the site - no framing (clickjacking on
 * the sign-in and payment pages), no plugins, no <base> or form posts to other sites - and leaves scripts and
 * styles alone (the 3D scene, the theme script). HSTS only in production, where the site is served over HTTPS.
 */
const SECURITY_HEADERS = [
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  ...(process.env.NODE_ENV === "production"
    ? [{ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" }]
    : []),
];

const nextConfig: NextConfig = {
  async headers() {
    return [{ source: "/:path*", headers: SECURITY_HEADERS }];
  },
  // The public pages are static (generateStaticParams) and revalidate their API data in the background.
  reactStrictMode: true,
  poweredByHeader: false,
  // A second build folder (NEXT_DIST_DIR) lets a production build run while `next dev` uses .next.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  // Django URLs end with "/", so Next must not 308 them away.
  skipTrailingSlashRedirect: true,
  // Car photos and slot images are public media served by the backend: the site serves them on its own origin.
  async rewrites() {
    return [{ source: "/media/:path*", destination: `${BACKEND_URL}/media/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default withNextIntl(nextConfig);
