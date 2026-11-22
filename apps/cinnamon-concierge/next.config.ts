import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

function loadRootPublicEnv(): Record<string, string> {
  const envPath = path.resolve(process.cwd(), "../../.env");
  if (!fs.existsSync(envPath)) {
    return {};
  }
  const result: Record<string, string> = {};
  for (const rawLine of fs.readFileSync(envPath, "utf8").split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#") || !line.includes("=")) {
      continue;
    }
    const idx = line.indexOf("=");
    const key = line.slice(0, idx).trim();
    const value = line
      .slice(idx + 1)
      .trim()
      .replace(/^["']|["']$/g, "");
    if (key.startsWith("NEXT_PUBLIC_") && process.env[key] === undefined) {
      result[key] = value;
    }
  }
  return result;
}

const nextConfig: NextConfig = {
  output: "standalone",
  env: loadRootPublicEnv(),
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
