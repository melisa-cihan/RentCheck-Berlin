import type { Metadata } from "next";
import { Instrument_Sans } from "next/font/google";
import type { ReactNode } from "react";
import { Footer } from "@/components/Footer";
import { Nav } from "@/components/Nav";
import "./globals.css";
import "maplibre-gl/dist/maplibre-gl.css";
import { Providers } from "./providers";

const sans = Instrument_Sans({ subsets: ["latin"], variable: "--font-sans" });

export const metadata: Metadata = {
  title: "MietCheck Berlin",
  description:
    "Wie weit liegen Berliner Angebotsmieten über der Mietpreisbremse? Mietspiegel 2026, eigene Erhebung.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="de" suppressHydrationWarning>
      <body className={`${sans.variable} font-sans antialiased`}>
        <Providers>
          <Nav />
          <main className="mx-auto max-w-[80rem] px-[var(--gutter)] pb-20">{children}</main>
          <Footer />
        </Providers>
      </body>
    </html>
  );
}
