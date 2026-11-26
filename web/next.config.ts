import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Silence multi-lockfile root inference when a parent package-lock exists
  outputFileTracingRoot: path.join(__dirname),
};

export default nextConfig;
