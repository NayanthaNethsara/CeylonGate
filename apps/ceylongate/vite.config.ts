import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const repoRoot = path.resolve(import.meta.dirname, "../..");

export default defineConfig({
  plugins: [react(), tailwindcss()],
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
});
