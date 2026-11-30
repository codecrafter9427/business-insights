"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearDemoSession, getDemoUser } from "@/lib/auth";
import { useEffect, useState } from "react";

const LINKS = [
  { href: "/dashboard", label: "Dashboard", live: true },
  { href: "/datasets", label: "Datasets", live: true },
  { href: "/imports", label: "Imports", live: true },
  { href: "/metrics", label: "Metrics", live: true },
  { href: "/insights", label: "Insights", live: true },
  { href: "/alerts", label: "Alerts", live: true },
  { href: "/connectors", label: "Connectors", live: true },
  { href: "/reports", label: "Reports", live: false },
];

export function AppNav() {
  const pathname = usePathname();
  const router = useRouter();
  const [email, setEmail] = useState<string | null>(null);
  const [role, setRole] = useState<string | null>(null);

  useEffect(() => {
    const user = getDemoUser();
    setEmail(user?.email ?? null);
    setRole(user?.role ?? null);
  }, []);

  function logout() {
    clearDemoSession();
    router.push("/login");
  }

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark" aria-hidden>
          BI
        </span>
        <div>
          <strong>Business Insights</strong>
          <p className="muted small">0.7.0-m7 · verified KPIs</p>
        </div>
      </div>
      <nav aria-label="Primary">
        <ul>
          {LINKS.map((link) => {
            const active =
              pathname === link.href || pathname.startsWith(`${link.href}/`);
            return (
              <li key={link.href}>
                <Link
                  href={link.href}
                  className={active ? "nav-link active" : "nav-link"}
                >
                  {link.label}
                  {!link.live ? <span className="badge">Soon</span> : null}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div className="sidebar-foot">
        <p className="muted small">
          {email ?? "Demo user"}
          {role ? ` · ${role}` : ""}
        </p>
        <button type="button" className="btn-ghost" onClick={logout}>
          Sign out
        </button>
      </div>
    </aside>
  );
}
