import type { NextConfig } from "next";

import { STATIC_SECURITY_HEADERS } from "./src/lib/security/csp";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/:path*",
        // CSP is emitted per request by middleware so every response carries a
        // fresh nonce. These headers never vary.
        headers: [...STATIC_SECURITY_HEADERS],
      },
    ];
  },
};

export default nextConfig;
