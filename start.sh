#!/usr/bin/env bash
# TrialBrowser — 一键启动脚本
# 用法: ./start.sh              # 启动所有服务
#       ./start.sh stop         # 停止所有服务
#       ./start.sh update       # 增量更新数据库（默认最近 7 天）
#       ./start.sh update 14    # 增量更新最近 14 天

set -e
cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()    { echo -e "${GREEN}[✓]${NC} $1"; }
warn()    { echo -e "${YELLOW}[!]${NC} $1"; }
section() { echo -e "\n${RED}──${NC} $1"; }

# ── Update mode ─────────────────────────────────────────
if [ "$1" = "update" ]; then
  DAYS="${2:-7}"
  SINCE=$(date -d "${DAYS} days ago" +%Y-%m-%d 2>/dev/null \
       || date -v-${DAYS}d +%Y-%m-%d)   # macOS fallback

  section "Incremental update (last ${DAYS} days, since ${SINCE})"

  # Make sure PostgreSQL is running
  if ! docker ps --format '{{.Names}}' | grep -q trialbrowser-pg; then
    docker start trialbrowser-pg > /dev/null 2>&1 || true
    echo -n "   Waiting for PostgreSQL"
    for i in $(seq 1 15); do
      docker exec trialbrowser-pg pg_isready -U trial -q 2>/dev/null && echo "" && break
      echo -n "."; sleep 1
    done
  fi

  cd "$PROJECT_DIR/backend"
  LOG="/tmp/trialbrowser-update-$(date +%Y%m%d).log"

  python3 -m pipeline.run --since "$SINCE" 2>&1 | tee "$LOG"

  echo ""
  section "Fetching ChEMBL mechanisms for new drugs"
  python3 -m pipeline.fetch_mechanisms 2>&1 | tee -a "$LOG"

  echo ""
  section "Rebuilding drug links & search index"
  python3 - <<'PYEOF' 2>&1 | tee -a "$LOG"
import psycopg
conn = psycopg.connect("postgresql://trial:trial123@localhost:5432/trialbrowser")
cur = conn.cursor()
# Update noise classification for new interventions
cur.execute("""
    UPDATE interventions SET is_noise = TRUE
    WHERE is_noise IS NULL AND (
        lower(name) IN ('placebo','sham procedure','saline','vehicle','sham')
        OR lower(name) LIKE '%standard of care%'
        OR lower(name) LIKE '%usual care%'
        OR lower(name) LIKE '%best supportive care%'
        OR lower(name) LIKE '%background therapy%'
        OR (lower(name) LIKE '%agonist%' AND length(name) < 40)
        OR (lower(name) LIKE '%inhibitor%' AND length(name) < 40)
        OR (lower(name) LIKE '%antibody%' AND length(name) < 45)
    )
""")
cur.execute("UPDATE interventions SET is_noise = FALSE WHERE is_noise IS NULL")
# Insert new trial_drugs links (exact + suffix + prefix matching)
cur.execute("""
    INSERT INTO trial_drugs (nct_id, drug_id)
    SELECT DISTINCT i.nct_id, ds.drug_id
    FROM interventions i
    JOIN drug_synonyms ds
      ON lower(i.name) = lower(ds.synonym)
      OR lower(i.name) = lower(ds.synonym || ' injection')
      OR lower(i.name) = lower(ds.synonym || ' tablet')
    WHERE (i.is_noise = FALSE OR i.is_noise IS NULL)
    ON CONFLICT DO NOTHING
""")
cur.execute("""
    INSERT INTO trial_drugs (nct_id, drug_id)
    SELECT DISTINCT i.nct_id, ds.drug_id
    FROM interventions i
    JOIN drug_synonyms ds
      ON lower(i.name) LIKE lower(ds.synonym) || ' %'
      OR lower(i.name) LIKE lower(ds.synonym) || '(%'
    WHERE (i.is_noise = FALSE OR i.is_noise IS NULL)
      AND length(ds.synonym) >= 5
    ON CONFLICT DO NOTHING
""")
conn.commit()
# Refresh full-text search view (title + conditions + keywords)
cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY trial_search")
conn.commit()
# Refresh precomputed target/drug summary views (used by /api/targets, /api/drugs)
cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_targets")
cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_drugs")
cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_sponsors_top")
conn.commit()
cur.execute("SELECT COUNT(*) FROM trials")
print(f"[✓] trials: {cur.fetchone()[0]:,}")
cur.execute("SELECT COUNT(*) FROM trial_drugs")
print(f"[✓] trial_drugs: {cur.fetchone()[0]:,}")
conn.close()
PYEOF

  echo ""
  info "Update complete — log saved to $LOG"
  echo ""
  exit 0
fi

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
      --shm-size=1g \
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
