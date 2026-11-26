"""
CLI demo reset — re-seeds deterministic fictional data.

Usage (from backend/ with venv active):
  python -m scripts.demo_reset

Equivalent to POST /api/v1/demo/reset as admin.
"""

from __future__ import annotations

from scripts.seed import seed


def main() -> None:
    print("Resetting Business Insights demo data…")
    seed()
    print("Done. Demo login: demo@insights.example.com / demo")


if __name__ == "__main__":
    main()
