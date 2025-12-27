"""
Tests for song matching functionality.
"""

import pytest
from unittest.mock import Mock

from music_sync.core.models import Song, Artist, MatchResult
from music_sync.core.matcher import (
    SongMatcher, MatchConfig, MatchMethod, get_match_stats
)


class TestMatchConfig:
    """Tests for MatchConfig."""

    def test_default_config(self):
        """Test default configuration values."""
        config = MatchConfig()
        assert config.use_isrc is True
        assert config.use_fuzzy is True
        assert config.min_confidence == 0.7
        assert config.search_limit == 5

    def test_custom_config(self):
        """Test custom configuration."""
        config = MatchConfig(
            use_isrc=False,
            use_fuzzy=False,
            min_confidence=0.9,
            search_limit=10
        )
        assert config.use_isrc is False
        assert config.use_fuzzy is False
        assert config.min_confidence == 0.9
        assert config.search_limit == 10


class TestSongMatcher:
    """Tests for SongMatcher."""

    @pytest.fixture
    def matcher(self, mock_youtube_service):
        """Create a matcher with mock service."""
        return SongMatcher(
            target_service=mock_youtube_service,
            config=MatchConfig()
        )

    @pytest.fixture
    def source_song(self):
        """Create a source song for matching."""
        return Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            isrc="GBARL9300135",
            platform_ids={"spotify": "4uLU6hMCjMI75M1A2tKUQC"}
        )

    # =========================================================================
    # Basic Matching Tests
    # =========================================================================

    def test_match_by_search_exact(self, matcher, source_song):
        """Test matching by exact title/artist search."""
        # Disable ISRC matching to test search path
        matcher.config.use_isrc = False

        result = matcher.match(source_song)

        assert result.matched_song is not None
        assert result.matched_song.title == "Never Gonna Give You Up"
        assert result.confidence >= 0.7

    def test_match_not_found(self, matcher):
        """Test when no match is found."""
        song = Song(
            title="Some Unknown Song That Doesn't Exist",
            artists=[Artist(name="Unknown Artist XYZ")]
        )
        result = matcher.match(song)

        assert result.matched_song is None
        assert result.confidence == 0.0
        assert result.match_method == MatchMethod.NOT_FOUND.value

    def test_match_many(self, matcher, sample_songs_list):
        """Test matching multiple songs."""
        # Only test first 2 songs that have mock responses
        songs = sample_songs_list[:2]
        results = matcher.match_many(songs)

        assert len(results) == 2
        # First song (Rick Astley) should match
        assert results[0].matched_song is not None

    def test_match_many_with_progress(self, matcher, sample_songs_list):
        """Test matching with progress callback."""
        progress_calls = []

        def on_progress(current, total):
            progress_calls.append((current, total))

        songs = sample_songs_list[:2]
        results = matcher.match_many(songs, progress_callback=on_progress)

        assert len(progress_calls) == 2
        assert progress_calls[0] == (1, 2)
        assert progress_calls[1] == (2, 2)

    # =========================================================================
    # ISRC Matching Tests
    # =========================================================================

    def test_match_by_isrc_not_implemented(self, mock_youtube_service, source_song):
        """Test ISRC matching when service doesn't support it."""
        # Mock service raises NotImplementedError for ISRC lookup
        mock_youtube_service.get_song_by_isrc.side_effect = NotImplementedError

        matcher = SongMatcher(
            target_service=mock_youtube_service,
            config=MatchConfig(use_isrc=True)
        )

        result = matcher.match(source_song)

        # Should fall back to search
        assert result.matched_song is not None
        assert result.match_method != MatchMethod.ISRC.value

    def test_match_by_isrc_success(self, mock_youtube_service, source_song):
        """Test successful ISRC matching."""
        matched_song = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            platform_ids={"youtube_music": "dQw4w9WgXcQ"}
        )
        mock_youtube_service.get_song_by_isrc.return_value = matched_song

        matcher = SongMatcher(
            target_service=mock_youtube_service,
            config=MatchConfig(use_isrc=True)
        )

        result = matcher.match(source_song)

        assert result.matched_song is not None
        assert result.confidence == 1.0
        assert result.match_method == MatchMethod.ISRC.value

    def test_match_isrc_disabled(self, mock_youtube_service, source_song):
        """Test that ISRC is skipped when disabled."""
        matched_song = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            platform_ids={"youtube_music": "dQw4w9WgXcQ"}
        )
        mock_youtube_service.get_song_by_isrc.return_value = matched_song

        matcher = SongMatcher(
            target_service=mock_youtube_service,
            config=MatchConfig(use_isrc=False)
        )

        result = matcher.match(source_song)

        # Should not have called ISRC lookup
        mock_youtube_service.get_song_by_isrc.assert_not_called()

    # =========================================================================
    # Fuzzy Matching Tests
    # =========================================================================

    def test_fuzzy_match_similar_title(self, mock_youtube_service):
        """Test fuzzy matching with similar but not exact title."""
        source = Song(
            title="Never Gonna Give You Up (Remastered)",
            artists=[Artist(name="Rick Astley")]
        )

        matcher = SongMatcher(
            target_service=mock_youtube_service,
            config=MatchConfig(use_fuzzy=True, min_confidence=0.6)
        )

        result = matcher.match(source)

        # Should still match despite (Remastered) suffix
        assert result.matched_song is not None

    def test_fuzzy_match_below_threshold(self):
        """Test fuzzy matching below confidence threshold."""
        # Create a fresh mock service for this test
        mock_service = Mock()
        mock_service.name = "YouTube Music"
        mock_service.get_song_by_isrc.return_value = None

        # Service returns a completely different song
        mock_service.search_songs.return_value = [
            Song(
                title="Completely Different Song",
                artists=[Artist(name="Different Artist")],
                platform_ids={"youtube_music": "xyz"}
            )
        ]

        source = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")]
        )

        matcher = SongMatcher(
            target_service=mock_service,
            config=MatchConfig(use_isrc=False, use_fuzzy=True, min_confidence=0.9)
        )

        result = matcher.match(source)

        # Should not match due to low confidence
        assert result.confidence < 0.9 or result.matched_song is None


class TestMatcherNormalization:
    """Tests for string normalization in matching."""

    @pytest.fixture
    def matcher(self, mock_youtube_service):
        return SongMatcher(target_service=mock_youtube_service)

    def test_normalize_lowercase(self, matcher):
        """Test that normalization lowercases strings."""
        result = matcher._normalize("HELLO WORLD")
        assert result == "hello world"

    def test_normalize_remastered(self, matcher):
        """Test removal of remastered suffix."""
        result = matcher._normalize("Song Title (Remastered)")
        assert "remaster" not in result

    def test_normalize_deluxe(self, matcher):
        """Test removal of deluxe suffix."""
        result = matcher._normalize("Album (Deluxe Edition)")
        assert "deluxe" not in result

    def test_normalize_explicit(self, matcher):
        """Test removal of explicit tag."""
        result = matcher._normalize("Song [Explicit]")
        assert "explicit" not in result

    def test_normalize_whitespace(self, matcher):
        """Test normalization of extra whitespace."""
        result = matcher._normalize("  Too   Many    Spaces  ")
        assert result == "too many spaces"


class TestMatcherSimilarity:
    """Tests for string similarity calculation."""

    @pytest.fixture
    def matcher(self, mock_youtube_service):
        return SongMatcher(target_service=mock_youtube_service)

    def test_similarity_identical(self, matcher):
        """Test similarity of identical strings."""
        score = matcher._string_similarity("hello", "hello")
        assert score == 1.0

    def test_similarity_empty(self, matcher):
        """Test similarity with empty strings."""
        assert matcher._string_similarity("", "") == 0.0
        assert matcher._string_similarity("hello", "") == 0.0
        assert matcher._string_similarity("", "hello") == 0.0

    def test_similarity_contained(self, matcher):
        """Test similarity when one string contains another."""
        score = matcher._string_similarity("hello", "hello world")
        # Bigram similarity: "hello" has bigrams {he, el, ll, lo}
        # "hello world" has {he, el, ll, lo, o , ' w', wo, or, rl, ld}
        # Overlap is 4 bigrams, so similarity is moderate
        assert score > 0.3
        assert score < 1.0

    def test_similarity_different(self, matcher):
        """Test similarity of very different strings."""
        score = matcher._string_similarity("abc", "xyz")
        assert score < 0.5


class TestMatcherSongSimilarity:
    """Tests for song-to-song similarity calculation."""

    @pytest.fixture
    def matcher(self, mock_youtube_service):
        return SongMatcher(target_service=mock_youtube_service)

    def test_calculate_similarity_exact(self, matcher):
        """Test similarity calculation for exact match."""
        source = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            duration_ms=213000
        )
        candidate = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            duration_ms=213000
        )

        confidence, is_exact = matcher._calculate_similarity(source, candidate)

        assert confidence >= 0.95
        assert is_exact is True

    def test_calculate_similarity_different_artist(self, matcher):
        """Test similarity with different artist."""
        source = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")]
        )
        candidate = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Some Cover Artist")]
        )

        confidence, is_exact = matcher._calculate_similarity(source, candidate)

        # Same title but different artist should have lower confidence
        assert confidence < 0.9
        assert is_exact is False

    def test_calculate_similarity_duration_bonus(self, matcher):
        """Test that matching duration adds confidence bonus."""
        source = Song(
            title="Test Song",
            artists=[Artist(name="Test Artist")],
            duration_ms=180000  # 3:00
        )
        candidate_close = Song(
            title="Test Song",
            artists=[Artist(name="Test Artist")],
            duration_ms=181000  # 3:01 - within 3 seconds
        )
        candidate_far = Song(
            title="Test Song",
            artists=[Artist(name="Test Artist")],
            duration_ms=240000  # 4:00 - very different
        )

        conf_close, _ = matcher._calculate_similarity(source, candidate_close)
        conf_far, _ = matcher._calculate_similarity(source, candidate_far)

        assert conf_close > conf_far


class TestGetMatchStats:
    """Tests for match statistics calculation."""

    def test_empty_results(self):
        """Test stats with no results."""
        stats = get_match_stats([])

        assert stats["total"] == 0
        assert stats["matched"] == 0
        assert stats["not_found"] == 0
        assert stats["match_rate"] == 0.0

    def test_all_matched(self):
        """Test stats when all songs matched."""
        source = Song(title="Test", artists=[])
        matched = Song(title="Test", artists=[])

        results = [
            MatchResult(source, matched, 0.9, "exact"),
            MatchResult(source, matched, 0.8, "fuzzy"),
        ]

        stats = get_match_stats(results)

        assert stats["total"] == 2
        assert stats["matched"] == 2
        assert stats["not_found"] == 0
        assert stats["match_rate"] == 1.0

    def test_none_matched(self):
        """Test stats when no songs matched."""
        source = Song(title="Test", artists=[])

        results = [
            MatchResult(source, None, 0.0, "not_found"),
            MatchResult(source, None, 0.0, "not_found"),
        ]

        stats = get_match_stats(results)

        assert stats["matched"] == 0
        assert stats["not_found"] == 2
        assert stats["match_rate"] == 0.0

    def test_mixed_results(self):
        """Test stats with mixed results."""
        source = Song(title="Test", artists=[])
        matched = Song(title="Test", artists=[])

        results = [
            MatchResult(source, matched, 1.0, "isrc"),
            MatchResult(source, matched, 0.9, "exact"),
            MatchResult(source, matched, 0.75, "fuzzy"),
            MatchResult(source, None, 0.0, "not_found"),
        ]

        stats = get_match_stats(results)

        assert stats["total"] == 4
        assert stats["matched"] == 3
        assert stats["not_found"] == 1
        assert stats["match_rate"] == 0.75
        assert stats["by_method"]["isrc"] == 1
        assert stats["by_method"]["exact"] == 1
        assert stats["by_method"]["fuzzy"] == 1
        assert stats["by_method"]["not_found"] == 1

    def test_average_confidence(self):
        """Test average confidence calculation."""
        source = Song(title="Test", artists=[])
        matched = Song(title="Test", artists=[])

        results = [
            MatchResult(source, matched, 1.0, "isrc"),
            MatchResult(source, matched, 0.8, "exact"),
            MatchResult(source, matched, 0.6, "fuzzy"),
        ]

        stats = get_match_stats(results)

        # Average of 1.0, 0.8, 0.6 = 0.8
        assert stats["avg_confidence"] == pytest.approx(0.8, rel=0.01)