#!/usr/bin/env bash
# Idempotently create local dev env files needed to boot the LC Pre-Check stack.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

FRONTEND_ENV="$ROOT/lc-precheck/frontend/.env.local"
BACKEND_ENV="$ROOT/lc-precheck/backend/.env"

set_var() {
  # set_var <file> <key> <value> : only write if key missing or blank
  local file="$1" key="$2" value="$3"
  touch "$file"
  local existing
  existing="$(sed -n "s/^${key}=//p" "$file" | tail -n1 || true)"
  if [ -n "$existing" ]; then
    return 0
  fi
  if grep -q "^${key}=" "$file"; then
    sed -i "s|^${key}=.*|${key}=${value}|" "$file"
  else
    printf '%s=%s\n' "$key" "$value" >> "$file"
  fi
}

set_var "$FRONTEND_ENV" NEXT_PUBLIC_API_URL "http://localhost:8000/api/v1"
set_var "$FRONTEND_ENV" NEXT_PUBLIC_SUPABASE_URL "${NEXT_PUBLIC_SUPABASE_URL:-}"
set_var "$FRONTEND_ENV" NEXT_PUBLIC_SUPABASE_ANON_KEY "${NEXT_PUBLIC_SUPABASE_ANON_KEY:-}"

set_var "$BACKEND_ENV" DATABASE_URL "sqlite+aiosqlite:///./lc_precheck.db"
set_var "$BACKEND_ENV" CORS_ORIGINS '["http://localhost:3000","http://localhost:8080"]'
set_var "$BACKEND_ENV" ANTHROPIC_API_KEY "${ANTHROPIC_API_KEY:-}"
set_var "$BACKEND_ENV" IS_ALLOY "${IS_ALLOY:-false}"

echo "Env files ready."
