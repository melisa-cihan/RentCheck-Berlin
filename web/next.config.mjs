/** @type {import('next').NextConfig} */
const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

const nextConfig = {
  reactStrictMode: true,
  // SWC's minifier breaks MapLibre's (already minified) worker handshake in production builds.
  swcMinify: false,
  // Addresses from before the English version.
  async redirects() {
    return [
      { source: "/mietcheck", destination: "/rent-check", permanent: false },
      { source: "/karte", destination: "/map", permanent: false },
      { source: "/methodik", destination: "/methodology", permanent: false },
    ];
  },
  // The browser talks to /api/* on the same origin; Next forwards it to the FastAPI backend.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
};

export default nextConfig;
