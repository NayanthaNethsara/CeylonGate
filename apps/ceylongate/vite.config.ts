import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type Plugin } from "vite";

const repoRoot = path.resolve(import.meta.dirname, "../..");

/**
 * Open Graph image URLs must be absolute. Fill `__WEB_ORIGIN__` in index.html
 * from NEXT_PUBLIC_CEYLONGATE_WEB_URL, or from Vercel's production domain when
 * that is not set. With neither, the paths stay relative.
 */
function webOrigin(mode: string): Plugin {
  const env = loadEnv(mode, repoRoot, "NEXT_PUBLIC_");
  const vercelHost = process.env.VERCEL_PROJECT_PRODUCTION_URL;
  const origin = (
    env.NEXT_PUBLIC_CEYLONGATE_WEB_URL || (vercelHost ? `https://${vercelHost}` : "")
  ).replace(/\/$/, "");
  return {
    name: "web-origin",
    transformIndexHtml: (html) => html.replaceAll("__WEB_ORIGIN__", origin),
  };
}

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss(), webOrigin(mode)],
  envDir: repoRoot,
  envPrefix: "NEXT_PUBLIC_",
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  server: {
    port: Number(process.env.CEYLONGATE_WEB_PORT ?? 3000),
    strictPort: true,
  },
  preview: {
    port: Number(process.env.CEYLONGATE_WEB_PORT ?? 3000),
  },
}));
