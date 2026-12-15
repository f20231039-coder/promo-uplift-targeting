import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  // On Vercel the agent runs as the Python function api/index.py; locally it is uvicorn on :8000.
  async rewrites() {
    return process.env.VERCEL ? [{ source: "/api/agent/:path*", destination: "/api/" }] : [];
  },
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
