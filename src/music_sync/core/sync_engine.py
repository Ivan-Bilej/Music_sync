"""
Sync engine for synchronizing music between platforms.

This module orchestrates the process of syncing liked songs and playlists
between different music streaming services.

Usage:
    from music_sync.core.sync_engine import SyncEngine

    engine = SyncEngine(
        source=spotify_service,
        target=youtube_music_service,
    )

    # Sync liked songs
    result = engine.sync_liked_songs()
    print(f"Synced: {result.synced}, Already present: {result.already_present}")
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Callable
from .models import Song, SyncResult
from .matcher import SongMatcher, MatchConfig


if TYPE_CHECKING:
    from ..services.base import MusicService


class SyncDirection(Enum):
    """Direction of sync operation."""
    SOURCE_TO_TARGET = "source_to_target"
    TARGET_TO_SOURCE = "target_to_source"
    BIDIRECTIONAL = "bidirectional"


@dataclass
class SyncOptions:
    """Options for sync operation."""

    # Whether to actually perform changes (False = dry run)
    dry_run: bool = False

    # Matching configuration
    match_config: MatchConfig = field(default_factory=MatchConfig)

    # Skip songs that couldn't be matched
    skip_unmatched: bool = True

    # Maximum songs to sync (None = all)
    limit: int | None = None


@dataclass
class SyncProgress:
    """Progress information during sync."""
    phase: str
    current: int
    total: int
    message: str = ""


class SyncEngine:
    """
    Orchestrates synchronization between music services.

    Handles:
    - Fetching songs from source
    - Matching songs on target
    - Syncing (liking/adding) songs
    - Tracking results and statistics

    Args:
        source: Source music service (songs come from here)
        target: Target music service (songs are synced to here)
        options: Sync configuration options

    Example:
        engine = SyncEngine(
            source=spotify,
            target=youtube_music,
        )

        # Preview what would be synced
        result = engine.sync_liked_songs(dry_run=True)
        print(f"Would sync {result.synced} songs")

        # Actually sync
        result = engine.sync_liked_songs()
        print(f"Synced {result.synced} songs")
    """

    def __init__(
        self,
        source: MusicService,
        target: MusicService,
        options: SyncOptions | None = None,
    ):
        self.source = source
        self.target = target
        self.options = options or SyncOptions()

        # Create matcher for target service
        self.matcher = SongMatcher(
            target_service=target,
            config=self.options.match_config,
        )

        # Progress callback
        self._progress_callback: Callable[[SyncProgress], None] | None = None

    def set_progress_callback(self, callback: Callable[[SyncProgress], None]) -> None:
        """Set callback for progress updates."""
        self._progress_callback = callback

    def _report_progress(self, phase: str, current: int, total: int, message: str = "") -> None:
        """Report progress to callback if set."""
        if self._progress_callback:
            self._progress_callback(SyncProgress(
                phase=phase,
                current=current,
                total=total,
                message=message,
            ))

    # =========================================================================
    # Main Sync Methods
    # =========================================================================

    def sync_liked_songs(
        self,
        dry_run: bool | None = None,
        limit: int | None = None,
    ) -> SyncResult:
        """
        Sync liked songs from source to target.

        Args:
            dry_run: If True, don't actually make changes.
                     Uses self.options.dry_run if not specified.
            limit: Maximum songs to sync. Uses self.options.limit if not specified.

        Returns:
            SyncResult with statistics about the sync operation
        """
        if dry_run is None:
            dry_run = self.options.dry_run
        if limit is None:
            limit = self.options.limit

        # Initialize result
        result = SyncResult(
            source_platform=self.source.name,
            target_platform=self.target.name,
        )

        # Phase 1: Fetch source songs
        self._report_progress("fetch_source", 0, 1, "Fetching liked songs from source...")
        try:
            source_songs = self.source.get_liked_songs(limit=limit)
        except Exception as e:
            # Can't proceed without source songs
            return result

        self._report_progress("fetch_source", 1, 1, f"Found {len(source_songs)} songs")

        if not source_songs:
            return result

        # Phase 2: Get target's liked songs (to check what's already there)
        self._report_progress("fetch_target", 0, 1, "Fetching target library...")
        try:
            target_songs = self.target.get_liked_songs(limit=5000)  # Get all
            target_ids = self._get_comparable_ids(target_songs)
        except Exception as e:
            # Can't fetch target, will check individually (slower)
            target_ids = set()

        self._report_progress("fetch_target", 1, 1, f"Found {len(target_ids)} existing songs")

        # Phase 3: Match and sync songs
        total = len(source_songs)

        for i, source_song in enumerate(source_songs):
            self._report_progress(
                "sync", i + 1, total,
                f"Processing: {source_song.title} - {source_song.artist_names}"
            )

            # Match on target
            match_result = self.matcher.match(source_song)

            if not match_result.matched_song:
                result.songs_not_found.append(source_song)
                continue

            matched_song = match_result.matched_song

            # Check if already in target library
            matched_id = self._get_song_comparable_id(matched_song)
            if matched_id and matched_id in target_ids:
                result.songs_already_present.append(source_song)
                continue

            # Sync (like) the song
            if dry_run:
                result.songs_synced.append(source_song)
            else:
                try:
                    success = self.target.like_song(matched_song)
                    if success:
                        result.songs_synced.append(source_song)
                        # Add to target_ids to avoid duplicates
                        if matched_id:
                            target_ids.add(matched_id)
                    else:
                        result.songs_failed.append((source_song, "Failed to like"))
                except Exception as e:
                    result.songs_failed.append((source_song, str(e)))

        self._report_progress("sync", total, total, "Sync complete!")

        return result

    def preview_sync(self, limit: int | None = None) -> dict:
        """
        Preview what would be synced without making changes.

        Args:
            limit: Maximum songs to check

        Returns:
            Dict with preview information
        """
        result = self.sync_liked_songs(dry_run=True, limit=limit)

        return {
            "would_sync": len(result.songs_synced),
            "already_present": len(result.songs_already_present),
            "not_found": len(result.songs_not_found),
            "songs_to_sync": [
                {"title": s.title, "artist": s.artist_names}
                for s in result.songs_synced[:20]  # Show first 20
            ],
            "songs_not_found": [
                {"title": s.title, "artist": s.artist_names}
                for s in result.songs_not_found[:20]
            ],
        }

    def get_diff(self, limit: int | None = None) -> dict:
        """
        Get difference between source and target libraries.

        Args:
            limit: Maximum songs to check

        Returns:
            Dict with songs only in source, only in target, and in both
        """
        # Fetch both libraries
        source_songs = self.source.get_liked_songs(limit=limit)
        target_songs = self.target.get_liked_songs(limit=limit)

        # Build lookup sets
        source_lookup = {}
        for song in source_songs:
            key = self._get_song_comparable_id(song) or f"{song.title}:{song.artist_names}"
            source_lookup[key] = song

        target_lookup = {}
        for song in target_songs:
            key = self._get_song_comparable_id(song) or f"{song.title}:{song.artist_names}"
            target_lookup[key] = song

        source_keys = set(source_lookup.keys())
        target_keys = set(target_lookup.keys())

        only_in_source = source_keys - target_keys
        only_in_target = target_keys - source_keys
        in_both = source_keys & target_keys

        return {
            "only_in_source": len(only_in_source),
            "only_in_target": len(only_in_target),
            "in_both": len(in_both),
            "source_songs_to_sync": [
                {"title": source_lookup[k].title, "artist": source_lookup[k].artist_names}
                for k in list(only_in_source)[:20]
            ],
            "target_songs_not_in_source": [
                {"title": target_lookup[k].title, "artist": target_lookup[k].artist_names}
                for k in list(only_in_target)[:20]
            ],
        }

    # =========================================================================
    # Helper Methods
    # =========================================================================

    def _get_comparable_ids(self, songs: list[Song]) -> set[str]:
        """Get a set of comparable IDs for quick lookup."""
        ids = set()
        for song in songs:
            song_id = self._get_song_comparable_id(song)
            if song_id:
                ids.add(song_id)
        return ids

    def _get_song_comparable_id(self, song: Song) -> str | None:
        """
        Get a comparable ID for a song.

        Uses ISRC if available, otherwise platform ID.
        """
        # ISRC is best for cross-platform comparison
        if song.isrc:
            return f"isrc:{song.isrc}"

        # Fall back to platform ID
        target_name = self.target.name.lower().replace(" ", "_")
        platform_id = song.get_platform_id(target_name)
        if platform_id:
            return f"{target_name}:{platform_id}"

        # Last resort: normalized title + artist
        if song.title and song.artists:
            normalized = f"{song.title.lower()}:{song.artists[0].name.lower()}"
            return f"title:{normalized}"

        return None


def create_sync_engine(
    source: MusicService,
    target: MusicService,
    dry_run: bool = False,
    use_fuzzy: bool = True,
    min_confidence: float = 0.7,
) -> SyncEngine:
    """
    Convenience function to create a configured sync engine.

    Args:
        source: Source music service
        target: Target music service
        dry_run: If True, don't make actual changes
        use_fuzzy: Enable fuzzy matching
        min_confidence: Minimum match confidence threshold

    Returns:
        Configured SyncEngine instance
    """
    options = SyncOptions(
        dry_run=dry_run,
        match_config=MatchConfig(
            use_fuzzy=use_fuzzy,
            min_confidence=min_confidence,
        ),
    )

    return SyncEngine(source=source, target=target, options=options)