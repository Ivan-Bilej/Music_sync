"""
Song matching across music platforms.

This module provides functionality to find matching songs between platforms
using various strategies: ISRC lookup, exact title/artist match, and fuzzy matching.

Usage:
    from music_sync.core.matcher import SongMatcher

    matcher = SongMatcher(target_service=youtube_music)

    # Match a single song
    result = matcher.match(spotify_song)
    if result.matched_song:
        print(f"Found: {result.matched_song.title} (confidence: {result.confidence})")

    # Match multiple songs
    results = matcher.match_many(spotify_songs)
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING
from .models import Song, MatchResult


if TYPE_CHECKING:
    from ..services.base import MusicService


class MatchMethod(Enum):
    """How a match was found."""
    ISRC = "isrc"  # Matched by ISRC (most reliable)
    EXACT = "exact"  # Exact title + artist match
    FUZZY = "fuzzy"  # Fuzzy title + artist match
    NOT_FOUND = "not_found"  # No match found


@dataclass
class MatchConfig:
    """Configuration for song matching."""

    # Whether to try ISRC lookup first (most reliable)
    use_isrc: bool = True

    # Whether to use fuzzy matching as fallback
    use_fuzzy: bool = True

    # Minimum confidence threshold (0.0 - 1.0) for fuzzy matches
    min_confidence: float = 0.7

    # Number of search results to check when matching
    search_limit: int = 5


class SongMatcher:
    """
    Matches songs from one platform to another.

    Uses a multi-strategy approach:
    1. ISRC lookup (if available and supported)
    2. Exact title + artist match
    3. Fuzzy matching (if enabled)

    Args:
        target_service: The music service to search for matches
        config: Matching configuration options

    Example:
        matcher = SongMatcher(target_service=youtube_music)

        # Match a Spotify song on YouTube Music
        result = matcher.match(spotify_song)

        if result.matched_song:
            print(f"Found match: {result.matched_song.title}")
            print(f"Method: {result.match_method}")
            print(f"Confidence: {result.confidence:.0%}")
    """

    def __init__(
            self,
            target_service: MusicService,
            config: MatchConfig | None = None,
    ):
        self.target_service = target_service
        self.config = config or MatchConfig()

    def match(self, song: Song) -> MatchResult:
        """
        Find a matching song on the target platform.

        Args:
            song: Song to find a match for

        Returns:
            MatchResult with matched song (if found), confidence, and method
        """
        # Strategy 1: ISRC lookup (most reliable)
        if self.config.use_isrc and song.isrc:
            result = self._match_by_isrc(song)
            if result.matched_song:
                return result

        # Strategy 2: Search by title + artist
        result = self._match_by_search(song)
        if result.matched_song:
            return result

        # No match found
        return MatchResult(
            source_song=song,
            matched_song=None,
            confidence=0.0,
            match_method=MatchMethod.NOT_FOUND.value,
        )

    def match_many(
            self,
            songs: list[Song],
            progress_callback: callable | None = None,
    ) -> list[MatchResult]:
        """
        Find matches for multiple songs.

        Args:
            songs: List of songs to match
            progress_callback: Optional callback(current, total) for progress updates

        Returns:
            List of MatchResult for each input song
        """
        results = []
        total = len(songs)

        for i, song in enumerate(songs):
            result = self.match(song)
            results.append(result)

            if progress_callback:
                progress_callback(i + 1, total)

        return results

    # =========================================================================
    # Matching Strategies
    # =========================================================================

    def _match_by_isrc(self, song: Song) -> MatchResult:
        """
        Try to match by ISRC (International Standard Recording Code).

        ISRC is the most reliable matching method as it's a unique
        identifier for each recording.
        """
        if not song.isrc:
            return MatchResult(
                source_song=song,
                matched_song=None,
                confidence=0.0,
                match_method=MatchMethod.NOT_FOUND.value,
            )

        try:
            # Check if target service supports ISRC lookup
            matched = self.target_service.get_song_by_isrc(song.isrc)

            if matched:
                return MatchResult(
                    source_song=song,
                    matched_song=matched,
                    confidence=1.0,  # ISRC match is 100% confidence
                    match_method=MatchMethod.ISRC.value,
                )
        except NotImplementedError:
            # Service doesn't support ISRC lookup
            pass
        except Exception:
            # ISRC lookup failed, continue to other methods
            pass

        return MatchResult(
            source_song=song,
            matched_song=None,
            confidence=0.0,
            match_method=MatchMethod.NOT_FOUND.value,
        )

    def _match_by_search(self, song: Song) -> MatchResult:
        """
        Try to match by searching title + artist.

        Returns the best matching result from search.
        """
        # Build search query
        query = self._build_search_query(song)
        if not query:
            return MatchResult(
                source_song=song,
                matched_song=None,
                confidence=0.0,
                match_method=MatchMethod.NOT_FOUND.value,
            )

        try:
            results = self.target_service.search_songs(
                query=query,
                limit=self.config.search_limit,
            )

            if not results:
                return MatchResult(
                    source_song=song,
                    matched_song=None,
                    confidence=0.0,
                    match_method=MatchMethod.NOT_FOUND.value,
                )

            # Find best match from results
            best_match = None
            best_confidence = 0.0
            best_method = MatchMethod.NOT_FOUND

            for candidate in results:
                confidence, is_exact = self._calculate_similarity(song, candidate)

                if confidence > best_confidence:
                    best_confidence = confidence
                    best_match = candidate
                    best_method = MatchMethod.EXACT if is_exact else MatchMethod.FUZZY

            # Check if confidence meets threshold
            if best_match and best_confidence >= self.config.min_confidence:
                return MatchResult(
                    source_song=song,
                    matched_song=best_match,
                    confidence=best_confidence,
                    match_method=best_method.value,
                )

            # Fuzzy match below threshold
            if best_match and self.config.use_fuzzy and best_confidence > 0:
                return MatchResult(
                    source_song=song,
                    matched_song=best_match,
                    confidence=best_confidence,
                    match_method=MatchMethod.FUZZY.value,
                )

        except Exception:
            pass

        return MatchResult(
            source_song=song,
            matched_song=None,
            confidence=0.0,
            match_method=MatchMethod.NOT_FOUND.value,
        )

    # =========================================================================
    # Helper Methods
    # =========================================================================

    def _build_search_query(self, song: Song) -> str:
        """Build a search query from song metadata."""
        parts = []

        if song.title:
            parts.append(song.title)

        if song.artists:
            # Use first artist for search
            parts.append(song.artists[0].name)

        return " ".join(parts)

    def _calculate_similarity(self, source: Song, candidate: Song) -> tuple[float, bool]:
        """
        Calculate similarity between two songs.

        Returns:
            Tuple of (confidence score 0.0-1.0, is_exact_match)
        """
        title_score = self._string_similarity(
            self._normalize(source.title),
            self._normalize(candidate.title),
        )

        # Compare artists
        artist_score = 0.0
        if source.artists and candidate.artists:
            source_artists = {self._normalize(a.name) for a in source.artists}
            candidate_artists = {self._normalize(a.name) for a in candidate.artists}

            # Check for any matching artist
            if source_artists & candidate_artists:
                artist_score = 1.0
            else:
                # Fuzzy match on first artist
                artist_score = self._string_similarity(
                    self._normalize(source.artists[0].name),
                    self._normalize(candidate.artists[0].name),
                )

        # Weighted average (title is more important)
        confidence = (title_score * 0.6) + (artist_score * 0.4)

        # Check for exact match
        is_exact = title_score == 1.0 and artist_score >= 0.9

        # Bonus for duration match (if available)
        if source.duration_ms and candidate.duration_ms:
            duration_diff = abs(source.duration_ms - candidate.duration_ms)
            # Within 3 seconds is a good sign
            if duration_diff < 3000:
                confidence = min(1.0, confidence + 0.1)
            # Very different duration is suspicious
            elif duration_diff > 30000:
                confidence *= 0.8

        return confidence, is_exact

    def _normalize(self, text: str | None) -> str:
        """Normalize text for comparison."""
        if not text:
            return ""

        # Lowercase
        text = text.lower()

        # Remove common suffixes/variations
        remove_patterns = [
            " (remaster)",
            " (remastered)",
            " - remaster",
            " - remastered",
            " (deluxe)",
            " (deluxe edition)",
            " (bonus track)",
            " (single version)",
            " (album version)",
            " (radio edit)",
            " (explicit)",
            " (clean)",
            " [explicit]",
            " [clean]",
        ]

        for pattern in remove_patterns:
            text = text.replace(pattern, "")

        # Remove extra whitespace
        text = " ".join(text.split())

        return text.strip()

    def _string_similarity(self, s1: str, s2: str) -> float:
        """
        Calculate similarity between two strings.

        Uses a simple approach: exact match or character-level similarity.
        For better results, consider using a library like rapidfuzz.
        """
        if not s1 or not s2:
            return 0.0

        if s1 == s2:
            return 1.0

        # Check if one contains the other
        if s1 in s2 or s2 in s1:
            shorter = min(len(s1), len(s2))
            longer = max(len(s1), len(s2))
            return shorter / longer

        # Simple character-based similarity (Jaccard on character bigrams)
        def get_bigrams(s: str) -> set:
            return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}

        bigrams1 = get_bigrams(s1)
        bigrams2 = get_bigrams(s2)

        if not bigrams1 or not bigrams2:
            return 0.0

        intersection = len(bigrams1 & bigrams2)
        union = len(bigrams1 | bigrams2)

        return intersection / union if union > 0 else 0.0


def get_match_stats(results: list[MatchResult]) -> dict:
    """
    Get statistics from match results.

    Args:
        results: List of MatchResult objects

    Returns:
        Dict with match statistics
    """
    total = len(results)

    if total == 0:
        return {
            "total": 0,
            "matched": 0,
            "not_found": 0,
            "match_rate": 0.0,
            "by_method": {},
            "avg_confidence": 0.0,
        }

    matched = [r for r in results if r.matched_song is not None]
    not_found = [r for r in results if r.matched_song is None]

    # Count by method
    by_method = {}
    for result in results:
        method = result.match_method
        by_method[method] = by_method.get(method, 0) + 1

    # Average confidence of matched songs
    avg_confidence = 0.0
    if matched:
        avg_confidence = sum(r.confidence for r in matched) / len(matched)

    return {
        "total": total,
        "matched": len(matched),
        "not_found": len(not_found),
        "match_rate": len(matched) / total,
        "by_method": by_method,
        "avg_confidence": avg_confidence,
    }