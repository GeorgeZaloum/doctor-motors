import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8010";

const nextConfig: NextConfig = {
  // The public pages are static (generateStaticParams) and revalidate their API data in the background.
  reactStrictMode: true,
  poweredByHeader: false,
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
