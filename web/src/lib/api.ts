const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8005";

export async function demoLogin(
  email: string,
  password: string
): Promise<{ access_token: string; user: { email: string; role: string } }> {
  const res = await fetch(`${API_BASE}/api/v1/auth/demo-login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const message =
      body?.error?.message ?? `Login failed (${res.status})`;
    throw new Error(message);
  }
  return res.json();
}

export { API_BASE };
