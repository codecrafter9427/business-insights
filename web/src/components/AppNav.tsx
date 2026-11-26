"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearDemoSession, getDemoUser } from "@/lib/auth";
import { useEffect, useState } from "react";

const LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/datasets", label: "Datasets" },
  { href: "/imports", label: "Imports" },
  { href: "/metrics", label: "Metrics" },
  { href: "/reports", label: "Reports" },
  { href: "/alerts", label: "Alerts" },
];

export function AppNav() {
  const pathname = usePathname();
  const router = useRouter();
  const [email, setEmail] = useState<string | null>(null);

  useEffect(() => {
    setEmail(getDemoUser()?.email ?? null);
  }, []);

  function logout() {
    clearDemoSession();
    router.push("/login");
  }

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark">BI</span>
        <div>
          <strong>Business Insights</strong>
          <p className="muted small">Scaffold</p>
        </div>
      </div>
      <nav aria-label="Primary">
        <ul>
          {LINKS.map((link) => (
            <li key={link.href}>
              <Link
                href={link.href}
                className={pathname === link.href ? "nav-link active" : "nav-link"}
              >
                {link.label}
                <span className="badge">Soon</span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <div className="sidebar-foot">
        <p className="muted small">{email ?? "Demo user"}</p>
        <button type="button" className="btn-ghost" onClick={logout}>
          Sign out
        </button>
      </div>
    </aside>
  );
}
