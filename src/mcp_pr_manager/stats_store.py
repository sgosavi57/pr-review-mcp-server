from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

STATS_FILE = Path(".mcp_stats.json")
_LOCK = threading.Lock()


@dataclass
class ReviewEvent:
    timestamp: float
    repo: str
    pr_number: int
    duration_s: float
    decision: str
    auto_merged: bool
    issues_critical: int
    issues_high: int
    issues_medium: int
    issues_low: int
    model: str | None = None
    # Expert agent tracking
    expert_security_enabled: bool = False
    expert_performance_enabled: bool = False
    expert_docs_enabled: bool = False
    expert_webdesign_enabled: bool = False
    # Suggested fixes tracking
    suggested_fixes_count: int = 0
    language: str | None = None


@dataclass
class StatsSummary:
    total_reviews: int
    total_time_saved_minutes: float
    auto_merge_rate: float
    issues_by_severity: dict[str, int]
    reviews_by_date: dict[str, int]
    recent_events: list[ReviewEvent]
    # Expert agent statistics
    expert_usage: dict[str, int]
    most_used_languages: dict[str, int]
    suggested_fixes_total: int
    avg_fixes_per_review: float


def log_review(event: ReviewEvent) -> None:
    """Log a review event to the stats store."""
    with _LOCK:
        data = _load()
        # Convert dataclass to dict
        data["events"].append(asdict(event))
        _save(data)


def get_summary() -> StatsSummary:
    """Calculate and return stats summary."""
    with _LOCK:
        data = _load()

    events = [ReviewEvent(**e) for e in data.get("events", [])]
    total = len(events)
    if total == 0:
        return StatsSummary(
            total_reviews=0,
            total_time_saved_minutes=0.0,
            auto_merge_rate=0.0,
            issues_by_severity={"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0},
            reviews_by_date={},
            recent_events=[],
            expert_usage={"security": 0, "performance": 0, "docs": 0, "webdesign": 0},
            most_used_languages={},
            suggested_fixes_total=0,
            avg_fixes_per_review=0.0,
        )

    # 15 mins saved per automated review (estimate)
    time_saved = total * 15.0 

    auto_merged_count = sum(1 for e in events if e.auto_merged)
    
    issues_breakdown = {
        "CRITICAL": sum(e.issues_critical for e in events),
        "HIGH": sum(e.issues_high for e in events),
        "MEDIUM": sum(e.issues_medium for e in events),
        "LOW": sum(e.issues_low for e in events),
    }

    # Group by date (YYYY-MM-DD)
    by_date: dict[str, int] = {}
    for e in events:
        date_str = time.strftime("%Y-%m-%d", time.localtime(e.timestamp))
        by_date[date_str] = by_date.get(date_str, 0) + 1

    # Calculate expert agent usage
    expert_usage = {
        "security": sum(1 for e in events if getattr(e, 'expert_security_enabled', False)),
        "performance": sum(1 for e in events if getattr(e, 'expert_performance_enabled', False)),
        "docs": sum(1 for e in events if getattr(e, 'expert_docs_enabled', False)),
        "webdesign": sum(1 for e in events if getattr(e, 'expert_webdesign_enabled', False)),
    }

    # Calculate language usage
    language_usage: dict[str, int] = {}
    for e in events:
        lang = getattr(e, 'language', None) or 'unknown'
        language_usage[lang] = language_usage.get(lang, 0) + 1

    # Calculate suggested fixes stats
    total_fixes = sum(getattr(e, 'suggested_fixes_count', 0) for e in events)
    avg_fixes = total_fixes / total if total > 0 else 0.0

    return StatsSummary(
        total_reviews=total,
        total_time_saved_minutes=time_saved,
        auto_merge_rate=round(auto_merged_count / total, 2) if total else 0.0,
        issues_by_severity=issues_breakdown,
        reviews_by_date=by_date,
        recent_events=events[-10:],  # Last 10
        expert_usage=expert_usage,
        most_used_languages=language_usage,
        suggested_fixes_total=total_fixes,
        avg_fixes_per_review=round(avg_fixes, 1),
    )


def _load() -> dict:
    if not STATS_FILE.exists():
        return {"events": []}
    try:
        return json.loads(STATS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"events": []}


def _save(data: dict) -> None:
    STATS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
