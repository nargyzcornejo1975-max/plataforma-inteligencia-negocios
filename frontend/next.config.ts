import type { NextConfig } from "next";

const api = process.env.API_URL ?? "http://127.0.0.1:8100";

const config: NextConfig = {
  // Solo la imagen de Docker usa el servidor independiente; en local se usa "next start".
  output: process.env.NEXT_STANDALONE ? "standalone" : undefined,
  poweredByHeader: false,
  // La API se sirve en el mismo origen: la cookie de sesión no necesita permisos entre sitios.
  rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
  headers: async () => [{
    source: "/:path*",
    headers: [
      { key: "X-Frame-Options", value: "DENY" },
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "same-origin" },
    ],
  }],
};
export default config;
