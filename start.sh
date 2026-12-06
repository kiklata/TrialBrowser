#!/usr/bin/env bash
# TrialBrowser — 一键启动脚本
# 用法: ./start.sh
#       ./start.sh stop   # 停止所有服务

set -e
cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()    { echo -e "${GREEN}[✓]${NC} $1"; }
warn()    { echo -e "${YELLOW}[!]${NC} $1"; }
section() { echo -e "\n${RED}──${NC} $1"; }

# ── Stop mode ───────────────────────────────────────────
if [ "$1" = "stop" ]; then
  section "Stopping services"
  pkill -f "uvicorn api.main:app" 2>/dev/null && info "API stopped" || warn "API was not running"
  pkill -f "vite --port 5174"     2>/dev/null && info "Frontend stopped" || warn "Frontend was not running"
  docker stop trialbrowser-pg     2>/dev/null && info "PostgreSQL stopped" || warn "PostgreSQL was not running"
  exit 0
fi

# ── Start mode ──────────────────────────────────────────
echo ""
echo "  TrialBrowser — starting up"
echo "  ─────────────────────────────"

# 1. PostgreSQL
section "PostgreSQL"
if docker ps --format '{{.Names}}' | grep -q trialbrowser-pg; then
  info "Already running"
else
  if docker ps -a --format '{{.Names}}' | grep -q trialbrowser-pg; then
    docker start trialbrowser-pg > /dev/null
    info "Container restarted"
  else
    warn "Container not found — creating fresh one (data at ~/trialbrowser-pgdata)"
    docker run -d \
      --name trialbrowser-pg \
      -e POSTGRES_DB=trialbrowser \
      -e POSTGRES_USER=trial \
      -e POSTGRES_PASSWORD=trial123 \
      -v ~/trialbrowser-pgdata:/var/lib/postgresql/data \
      -p 5432:5432 \
      postgres:16 > /dev/null
    info "Container created"
  fi
  # Wait for Postgres to accept connections
  echo -n "   Waiting for PostgreSQL"
  for i in $(seq 1 15); do
    if docker exec trialbrowser-pg pg_isready -U trial -q 2>/dev/null; then
      echo ""
      break
    fi
    echo -n "."
    sleep 1
  done
  info "PostgreSQL ready"
fi

# 2. FastAPI
section "FastAPI (port 8751)"
if lsof -ti:8751 > /dev/null 2>&1; then
  info "Already running on :8751"
else
  cd "$PROJECT_DIR/backend"
  uvicorn api.main:app --host 0.0.0.0 --port 8751 --log-level warning \
    > /tmp/trialbrowser-api.log 2>&1 &
  sleep 2
  if curl -s http://localhost:8751/health > /dev/null 2>&1; then
    info "API started (logs: /tmp/trialbrowser-api.log)"
  else
    warn "API may have failed — check /tmp/trialbrowser-api.log"
  fi
fi

# 3. Vite frontend
section "Frontend (port 5174)"
if lsof -ti:5174 > /dev/null 2>&1; then
  info "Already running on :5174"
else
  cd "$PROJECT_DIR/frontend-app"
  npm run dev -- --port 5174 --bypass-lock \
    > /tmp/trialbrowser-frontend.log 2>&1 &
  sleep 3
  if curl -s http://localhost:5174 > /dev/null 2>&1; then
    info "Frontend started (logs: /tmp/trialbrowser-frontend.log)"
  else
    warn "Frontend may have failed — check /tmp/trialbrowser-frontend.log"
  fi
fi

# ── Summary ─────────────────────────────────────────────
echo ""
echo "  ─────────────────────────────"
echo -e "  ${GREEN}App:${NC}      http://localhost:5174"
echo -e "  ${GREEN}API docs:${NC} http://localhost:8751/docs"
echo -e "  ${GREEN}Stop:${NC}     ./start.sh stop"
echo ""
