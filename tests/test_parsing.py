from datetime import datetime, timezone

import pytest

from ytlab.core import (
    about_block,
    baseline_stats,
    framework_from_pattern,
    initial_data,
    parse_count,
    parse_duration,
    parse_rel_date,
    title_pattern,
    title_signature,
)

AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1.2M views", 1_200_000),
        ("601K subscribers", 601_000),
        ("1.6B", 1_600_000_000),
        ("1.6 billion views", 1_600_000_000),
        ("6,537,008,066 views", 6_537_008_066),
        ("No views", 0),
        ("abc", None),
        ("", None),
        (123, 123),
    ],
)
def test_parse_count(text, expected):
    assert parse_count(text) == expected


@pytest.mark.parametrize(
    "text, days",
    [
        ("3w ago", 21),
        ("2mo ago", 61),
        ("1 year ago", 365),
        ("Streamed 2 days ago", 2),
        ("5h ago", 0),
        ("yesterday", None),
        ("", None),
    ],
)
def test_parse_rel_date(text, days):
    result = parse_rel_date(text, at=AT)
    if days is None:
        assert result is None
    else:
        assert round((AT - result).total_seconds() / 86400) == days


@pytest.mark.parametrize(
    "text, expected",
    [
        ("3:29:54", 12594),
        ("45:18", 2718),
        ("18 minutes, 38 seconds", 1118),
        ("22 minutes, 40 seconds", 1360),
        ("1 hour, 2 minutes", 3720),
        ("", None),
    ],
)
def test_parse_duration(text, expected):
    assert parse_duration(text) == expected


def test_initial_data_reads_script_variable():
    html = '<script>var ytInitialData = {"a": 1};</script>'
    assert initial_data(html) == {"a": 1}


def test_initial_data_returns_empty_on_garbage():
    assert initial_data("<html>no data</html>") == {}


def test_about_block_reads_the_last_about_panel():
    html = (
        '"aboutChannelViewModel":"schema-only"'
        + "x" * 100
        + '"aboutChannelViewModel":{"country":"Germany",'
        + '"subscriberCountText":"33.3M subscribers",'
        + '"viewCountText":"6,537,008,066 views",'
        + '"videoCountText":"806 videos",'
        + '"joinedDateText":{"content":"Joined Jan 7, 2013"}}'
    )
    result = about_block(html)
    assert result["country"] == "Germany"
    assert result["viewCountText"] == "6,537,008,066 views"
    assert result["joinedDateText"] == "Joined Jan 7, 2013"


def test_title_pattern_keeps_structure_words():
    assert title_pattern("Why This Console Sucked") == "why * sucked"
    assert title_pattern("Every Serpent in Hindu Mythology Explained in 12 Minutes") == (
        "every * in * explained in *"
    )


def test_title_signature_drops_connectors():
    assert title_signature("why * sucked") == "why sucked"
    assert title_signature("every * in * explained in *") == "every explained"


def test_framework_from_pattern_letters_placeholders():
    assert framework_from_pattern("why * sucked") == "Why [A] sucked"
    assert framework_from_pattern("every * in * explained") == "Every [A] in [B] explained"


def test_baseline_stats():
    stats = baseline_stats([100, 200, 300])
    assert stats["count"] == 3
    assert stats["averageViews"] == 200
    assert stats["medianViews"] == 200
    assert stats["stdevViews"] == 81.6
    assert stats["outlierCount"] == 0
    assert baseline_stats([]) == {"count": 0}
