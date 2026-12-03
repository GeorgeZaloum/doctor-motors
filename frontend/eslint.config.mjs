import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

// Design-system guard rails for components (see design-system/doctor-motors/MASTER.md):
// colors come from semantic tokens, and layout uses logical properties so RTL works.
const RAW_HEX = String.raw`/#[0-9a-fA-F]{3,8}\b/`;
const PHYSICAL_SIDES = String.raw`/(^|\s|:)-?(ml|mr|pl|pr|left|right|border-l|border-r|rounded-l|rounded-r|text-left|text-right)-/`;

const designSystemRules = {
  "no-restricted-syntax": [
    "error",
    {
      selector: `Literal[value=${RAW_HEX}]`,
      message: "Use a semantic color token (var(--color-*) or a Tailwind token class), not a raw hex value.",
    },
    {
      selector: `TemplateElement[value.raw=${RAW_HEX}]`,
      message: "Use a semantic color token (var(--color-*) or a Tailwind token class), not a raw hex value.",
    },
    {
      selector: `Literal[value=${PHYSICAL_SIDES}]`,
      message: "Use logical classes (ms/me/ps/pe/start/end/text-start/text-end) so the layout mirrors in RTL.",
    },
  ],
};

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    files: ["src/components/**/*.{ts,tsx}", "src/app/**/page.tsx"],
    rules: designSystemRules,
  },
  {
    // react-three-fiber: the scene graph and shader uniforms are mutated inside useFrame by
    // design (60 fps without React re-renders). The React Compiler immutability rule does not
    // model that, so it is off for the 3D folder only.
    files: ["src/components/three/**/*.{ts,tsx}"],
    rules: { "react-hooks/immutability": "off" },
  },
  {
    // The WebGL scene reads colors directly (CSS tokens do not reach shaders); they live in this one file.
    files: ["src/components/three/palette.ts"],
    rules: { "no-restricted-syntax": "off" },
  },
  globalIgnores([".next/**", "out/**", "build/**", "next-env.d.ts", "src/lib/api/schema.d.ts", "design-system/**"]),
]);

export default eslintConfig;
