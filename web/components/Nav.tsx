"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  ["/", "Equity"],
  ["/ranges", "Ranges"],
  ["/pushfold", "Push/Fold"],
  ["/solvers", "Solvers"],
  ["/about", "About"],
] as const;

export default function Nav() {
  const path = usePathname();
  return (
    <nav className="site">
      <div className="inner">
        <span className="brand">Poker Equity Engine</span>
        {LINKS.map(([href, label]) => (
          <Link key={href} href={href} className={`link${path === href ? " active" : ""}`}>
            {label}
          </Link>
        ))}
      </div>
    </nav>
  );
}
