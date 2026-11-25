import type { Metadata } from "next";
import "./globals.css";
import Nav from "@/components/Nav";
import ApiBanner from "@/components/ApiBanner";

export const metadata: Metadata = {
  title: "Poker Equity Engine",
  description: "Equity calculator, range tools and game-theory solvers for study and analysis.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <ApiBanner />
        <Nav />
        <main className="container">{children}</main>
        <footer className="site">For study and analysis only.</footer>
      </body>
    </html>
  );
}
