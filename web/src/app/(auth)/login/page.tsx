"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { demoLogin } from "@/lib/api";
import { saveDemoSession } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("demo@insights.example.com");
  const [password, setPassword] = useState("demo");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const data = await demoLogin(email, password);
      saveDemoSession(data.access_token, data.user);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
      // Offline / API-down fallback for scaffold demos
      if (email === "demo@insights.example.com" && password === "demo") {
        saveDemoSession("local-demo-token", {
          email,
          role: "admin",
          organization: "Demo Insights Org",
        });
        router.push("/dashboard");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-page">
      <form className="login-card" onSubmit={onSubmit}>
        <p className="eyebrow">Business Insights</p>
        <h1>Demo login</h1>
        <p className="muted">
          Placeholder auth for portfolio demos. Not production security.
        </p>
        <label>
          Email
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error ? <p className="error">{error}</p> : null}
        <button className="btn-primary" type="submit" disabled={loading}>
          {loading ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </main>
  );
}
