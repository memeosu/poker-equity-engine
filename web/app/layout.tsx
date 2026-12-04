import type { Metadata, Viewport } from "next";
import { Barlow, Barlow_Condensed } from "next/font/google";
import "./globals.css";
import Link from "next/link";
import Nav from "@/components/Nav";
import ApiBanner from "@/components/ApiBanner";

const barlow = Barlow({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--font-barlow", display: "swap" });
const condensed = Barlow_Condensed({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-barlow-condensed",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Poker Odds Lab", template: "%s · Poker Odds Lab" },
  description:
    "Play-money Texas Hold'em with up to three friends or against the computer, with an odds calculator and hand charts built on the same engine.",
};

export const viewport: Viewport = { themeColor: "#13212f", colorScheme: "dark" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${barlow.variable} ${condensed.variable}`}>
      <body>
        <a href="#main" className="skip-link">Skip to content</a>
        <ApiBanner />
        <Nav />
        <main id="main" className="container">{children}</main>
        <footer className="site">
          <span>Play chips only. They cannot be bought, cashed out or exchanged.</span>
          <Link href="/about">Poker terms explained</Link>
        </footer>
      </body>
    </html>
  );
}
