"""
Core models and logic for the music sync application.

These platform-agnostic models serve as the backbone for syncing
music between different streaming services.
"""

from .models import (
    Artist,
    Album,
    Song,
    Playlist,
    LikeStatus,
    SyncResult,
    MatchResult,
    PlatformIds,
)

from .matcher import (
    SongMatcher,
    MatchConfig,
    MatchMethod,
    get_match_stats,
)

from .sync_engine import (
    SyncEngine,
    SyncOptions,
    SyncDirection,
    SyncProgress,
    create_sync_engine,
)

__all__ = [
    # Models
    "Artist",
    "Album",
    "Song",
    "Playlist",
    "LikeStatus",
    "SyncResult",
    "MatchResult",
    "PlatformIds",
    # Matcher
    "SongMatcher",
    "MatchConfig",
    "MatchMethod",
    "get_match_stats",
    # Sync Engine
    "SyncEngine",
    "SyncOptions",
    "SyncDirection",
    "SyncProgress",
    "create_sync_engine",
]