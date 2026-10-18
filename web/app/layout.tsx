import type { Metadata } from "next";
import { Inter } from "next/font/google";
import type { ReactNode } from "react";
import { Nav } from "@/components/Nav";
import "./globals.css";
import "maplibre-gl/dist/maplibre-gl.css";
import { Providers } from "./providers";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });

export const metadata: Metadata = {
  title: "MietCheck Berlin",
  description:
    "Wie weit liegen Berliner Angebotsmieten über der Mietpreisbremse? Mietspiegel 2026, eigene Erhebung.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="de" suppressHydrationWarning>
      <body className={`${inter.variable} font-sans antialiased`}>
        <Providers>
          <Nav />
          <main className="mx-auto max-w-7xl px-4 pb-16 pt-6 sm:px-6">{children}</main>
          <footer className="mx-auto max-w-7xl px-4 pb-8 text-xs text-muted sm:px-6">
            Berliner Mietspiegel 2026 · eigene Erhebung · keine Rechtsberatung.
          </footer>
        </Providers>
      </body>
    </html>
  );
}
