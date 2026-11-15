"""ytlab: free YouTube research for agents, backed by yt-dlp."""

from .core import (
    Cache,
    FetchError,
    InputError,
    Ytlab,
    YtlabError,
    baseline_stats,
    parse_count,
    parse_duration,
    parse_rel_date,
    score_rows,
    title_pattern,
    title_signature,
)

__version__ = "0.2.0"

__all__ = [
    "Ytlab",
    "Cache",
    "YtlabError",
    "InputError",
    "FetchError",
    "parse_count",
    "parse_duration",
    "parse_rel_date",
    "score_rows",
    "baseline_stats",
    "title_pattern",
    "title_signature",
    "__version__",
]
