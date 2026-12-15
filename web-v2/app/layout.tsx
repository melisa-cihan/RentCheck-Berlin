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
  title: "RentCheck Berlin",
  description:
    "How far are Berlin asking rents above the legal limit (Mietpreisbremse)? Mietspiegel 2026, own data collection.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-palette="forest" suppressHydrationWarning>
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
