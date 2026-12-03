// Regenerates src/lib/api/schema.d.ts from the running backend's OpenAPI schema.
// Usage: npm run gen:api   (BACKEND_URL defaults to http://127.0.0.1:8010)
import { execFileSync } from "node:child_process";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8010";
execFileSync(
  process.execPath,
  ["node_modules/openapi-typescript/bin/cli.js", `${backend}/api/schema/?format=json`, "-o", "src/lib/api/schema.d.ts"],
  { stdio: "inherit" },
);
