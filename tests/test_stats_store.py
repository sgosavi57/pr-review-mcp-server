"""Tests for stats_store module."""
from __future__ import annotations

from mcp_pr_manager.stats_store import ReviewEvent, get_summary, log_review


def test_log_and_retrieve_stats(tmp_path):
    """Test logging review events and retrieving summary."""
    # Override the stats file location
    import mcp_pr_manager.stats_store as stats_module
    original_file = stats_module.STATS_FILE
    stats_module.STATS_FILE = tmp_path / "test_stats.json"
    
    try:
        # Log a few review events
        event1 = ReviewEvent(
            timestamp=1700000000.0,
            repo="owner/repo1",
            pr_number=1,
            duration_s=5.0,
            decision="APPROVE",
            auto_merged=True,
            issues_critical=0,
            issues_high=0,
            issues_medium=1,
            issues_low=2,
        )
        
        event2 = ReviewEvent(
            timestamp=1700000100.0,
            repo="owner/repo2",
            pr_number=2,
            duration_s=10.0,
            decision="REQUEST_CHANGES",
            auto_merged=False,
            issues_critical=1,
            issues_high=1,
            issues_medium=0,
            issues_low=0,
        )
        
        log_review(event1)
        log_review(event2)
        
        # Retrieve summary
        summary = get_summary()
        
        assert summary.total_reviews == 2
        assert summary.total_time_saved_minutes == 30.0  # 2 reviews * 15 min
        assert summary.auto_merge_rate == 0.5  # 1 out of 2
        assert summary.issues_by_severity["CRITICAL"] == 1
        assert summary.issues_by_severity["HIGH"] == 1
        assert summary.issues_by_severity["MEDIUM"] == 1
        assert summary.issues_by_severity["LOW"] == 2
        assert len(summary.recent_events) == 2
        
    finally:
        stats_module.STATS_FILE = original_file


def test_empty_stats(tmp_path):
    """Test get_summary with no events."""
    import mcp_pr_manager.stats_store as stats_module
    original_file = stats_module.STATS_FILE
    stats_module.STATS_FILE = tmp_path / "empty_stats.json"
    
    try:
        summary = get_summary()
        
        assert summary.total_reviews == 0
        assert summary.total_time_saved_minutes == 0.0
        assert summary.auto_merge_rate == 0.0
        assert all(v == 0 for v in summary.issues_by_severity.values())
        assert len(summary.recent_events) == 0
        
    finally:
        stats_module.STATS_FILE = original_file
