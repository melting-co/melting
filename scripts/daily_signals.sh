#!/bin/bash

# Daily Signals - Run signal scraping via Claude Code
#
# Launches parallel Claude Code sessions to scrape all configured sources
# for funding and hiring signals.
#
# Usage:
#   ./scripts/daily_signals.sh                    # All sources
#   ./scripts/daily_signals.sh --type news        # News sources only
#   ./scripts/daily_signals.sh --type hiring      # Hiring sources only
#   ./scripts/daily_signals.sh --source yc        # Single source
#
# Logs: ~/.melting/signals/logs/{date}_daily_signals.log
#
# Cron example (daily at 6am PT):
#   0 6 * * * /path/to/scripts/daily_signals.sh >> ~/.melting/signals/logs/cron.log 2>&1

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

LOG_DIR="$HOME/.melting/signals/logs"
DATE=$(date +%Y-%m-%d)
LOG_FILE="$LOG_DIR/${DATE}_daily_signals.log"

mkdir -p "$LOG_DIR"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Parse arguments
SOURCE=""
TYPE=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --source)
            SOURCE="$2"
            shift 2
            ;;
        --type)
            TYPE="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--type news|hiring] [--source <source_id>]"
            exit 1
            ;;
    esac
done

# Source definitions
NEWS_SOURCES=(
    "techcrunch|https://techcrunch.com/category/fundraising/feed/"
    "builtin_nyc|https://www.builtinnyc.com/articles"
    "startups_gallery|https://startups.gallery/news"
)

HIRING_SOURCES=(
    "builtin_nyc|https://www.builtinnyc.com/jobs"
    "builtin_sf|https://www.builtinsf.com/jobs"
    "builtin_boston|https://www.builtinboston.com/jobs"
    "builtin_chicago|https://www.builtinchicago.com/jobs"
    "builtin_la|https://www.builtinla.com/jobs"
    "builtin_austin|https://www.builtinaustin.com/jobs"
    "builtin_seattle|https://www.builtinseattle.com/jobs"
    "builtin_colorado|https://www.builtincolorado.com/jobs"
    "startups_gallery|https://startups.gallery/jobs"
    "venturefizz|https://venturefizz.com/jobs/?filter-featured=1"
    "welcometothejungle|https://www.welcometothejungle.com/en/jobs"
    "yc|https://www.workatastartup.com/companies"
)

run_source() {
    local skill="$1"
    local source_id="$2"
    local url="$3"
    local source_log="$LOG_DIR/${DATE}_${source_id}_${skill}.log"

    log "Starting: $source_id ($skill)"

    if claude --print "/$skill $url" > "$source_log" 2>&1; then
        log "Completed: $source_id ($skill)"
    else
        log "FAILED: $source_id ($skill) - see $source_log"
    fi
}

# Build list of sources to run
declare -a PIDS

log "=== Daily Signals Run ==="
log "Date: $DATE"
log "Project: $PROJECT_DIR"

if [[ -n "$SOURCE" ]]; then
    # Single source mode
    log "Mode: single source ($SOURCE)"

    found=false
    for entry in "${NEWS_SOURCES[@]}"; do
        IFS='|' read -r id url <<< "$entry"
        if [[ "$id" == "$SOURCE" ]]; then
            run_source "scrape-news-signals" "$id" "$url" &
            PIDS+=($!)
            found=true
        fi
    done
    for entry in "${HIRING_SOURCES[@]}"; do
        IFS='|' read -r id url <<< "$entry"
        if [[ "$id" == "$SOURCE" ]]; then
            run_source "scrape-hiring-signals" "$id" "$url" &
            PIDS+=($!)
            found=true
        fi
    done

    if [[ "$found" == false ]]; then
        log "ERROR: Unknown source '$SOURCE'"
        exit 1
    fi
else
    # Type filter or all sources
    if [[ -z "$TYPE" || "$TYPE" == "news" ]]; then
        log "Running news sources (${#NEWS_SOURCES[@]})"
        for entry in "${NEWS_SOURCES[@]}"; do
            IFS='|' read -r id url <<< "$entry"
            run_source "scrape-news-signals" "$id" "$url" &
            PIDS+=($!)
        done
    fi

    if [[ -z "$TYPE" || "$TYPE" == "hiring" ]]; then
        log "Running hiring sources (${#HIRING_SOURCES[@]})"
        for entry in "${HIRING_SOURCES[@]}"; do
            IFS='|' read -r id url <<< "$entry"
            run_source "scrape-hiring-signals" "$id" "$url" &
            PIDS+=($!)
        done
    fi
fi

log "Launched ${#PIDS[@]} parallel jobs"

# Wait for all jobs to complete
FAILED=0
for pid in "${PIDS[@]}"; do
    if ! wait "$pid"; then
        FAILED=$((FAILED + 1))
    fi
done

log "=== Run Complete ==="
log "Total jobs: ${#PIDS[@]}"
log "Failed: $FAILED"
log "Log file: $LOG_FILE"
