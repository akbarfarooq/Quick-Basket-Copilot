import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  experimental: {
    // Allow multi-step Gemini + rate-limiter calls (>30s) in local dev rewrites.
    proxyTimeout: 120_000,
  },
  async rewrites() {
    if (process.env.NODE_ENV === "development") {
      return [
        {
          source: "/api/:path*",
          destination: "http://127.0.0.1:8000/api/:path*",
        },
      ];
    }
    return [];
  },
};

export default nextConfig;
