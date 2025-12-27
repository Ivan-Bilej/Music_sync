"""
Tests for core data models.
"""

import pytest
from datetime import date

from music_sync.core.models import (
    Song, Artist, Album, Playlist,
    LikeStatus, SyncResult, MatchResult, PlatformIds
)


class TestArtist:
    """Tests for Artist model."""

    def test_create_artist(self):
        """Test creating an artist with basic info."""
        artist = Artist(name="Rick Astley")
        assert artist.name == "Rick Astley"
        assert artist.platform_ids == {}

    def test_create_artist_with_platform_ids(self):
        """Test creating an artist with platform IDs."""
        artist = Artist(
            name="Rick Astley",
            platform_ids={"spotify": "abc123", "youtube_music": "xyz789"}
        )
        assert artist.platform_ids["spotify"] == "abc123"
        assert artist.platform_ids["youtube_music"] == "xyz789"


class TestAlbum:
    """Tests for Album model."""

    def test_create_album(self):
        """Test creating an album with basic info."""
        album = Album(name="Greatest Hits")
        assert album.name == "Greatest Hits"
        assert album.artists == []
        assert album.release_date is None

    def test_create_album_full(self, sample_artist):
        """Test creating an album with full info."""
        album = Album(
            name="Whenever You Need Somebody",
            artists=[sample_artist],
            release_date=date(1987, 11, 12),
            platform_ids={"spotify": "album123"}
        )
        assert album.name == "Whenever You Need Somebody"
        assert album.artists[0].name == "Rick Astley"
        assert album.release_date == date(1987, 11, 12)


class TestSong:
    """Tests for Song model."""

    def test_create_song_minimal(self):
        """Test creating a song with minimal required fields."""
        song = Song(
            title="Test Song",
            artists=[Artist(name="Test Artist")]
        )
        assert song.title == "Test Song"
        assert len(song.artists) == 1
        assert song.album is None
        assert song.isrc is None
        assert song.like_status == LikeStatus.NEUTRAL

    def test_create_song_full(self, sample_song):
        """Test creating a song with all fields."""
        assert sample_song.title == "Never Gonna Give You Up"
        assert sample_song.artists[0].name == "Rick Astley"
        assert sample_song.album.name == "Whenever You Need Somebody"
        assert sample_song.duration_ms == 213573
        assert sample_song.isrc == "GBARL9300135"
        assert sample_song.like_status == LikeStatus.LIKED

    def test_primary_artist(self, sample_song):
        """Test primary_artist property."""
        assert sample_song.primary_artist.name == "Rick Astley"

    def test_primary_artist_none(self):
        """Test primary_artist when no artists."""
        song = Song(title="Test", artists=[])
        assert song.primary_artist is None

    def test_artist_names_single(self, sample_song):
        """Test artist_names with single artist."""
        assert sample_song.artist_names == "Rick Astley"

    def test_artist_names_multiple(self):
        """Test artist_names with multiple artists."""
        song = Song(
            title="Collaboration",
            artists=[
                Artist(name="Artist One"),
                Artist(name="Artist Two"),
                Artist(name="Artist Three")
            ]
        )
        assert song.artist_names == "Artist One, Artist Two, Artist Three"

    def test_duration_formatted(self, sample_song):
        """Test duration_formatted property."""
        assert sample_song.duration_formatted == "3:33"

    def test_duration_formatted_none(self):
        """Test duration_formatted when duration is None."""
        song = Song(title="Test", artists=[])
        assert song.duration_formatted == ""

    def test_duration_formatted_short(self):
        """Test duration_formatted for short song."""
        song = Song(title="Test", artists=[], duration_ms=45000)
        assert song.duration_formatted == "0:45"

    def test_duration_formatted_long(self):
        """Test duration_formatted for long song."""
        song = Song(title="Test", artists=[], duration_ms=600000)  # 10 minutes
        assert song.duration_formatted == "10:00"

    def test_has_platform(self, sample_song):
        """Test has_platform method."""
        assert sample_song.has_platform("spotify") is True
        assert sample_song.has_platform("youtube_music") is False

    def test_get_platform_id(self, sample_song):
        """Test get_platform_id method."""
        assert sample_song.get_platform_id("spotify") == "4uLU6hMCjMI75M1A2tKUQC"
        assert sample_song.get_platform_id("youtube_music") is None

    def test_add_platform_id(self, sample_song):
        """Test adding platform ID via dict."""
        sample_song.platform_ids["youtube_music"] = "dQw4w9WgXcQ"
        assert sample_song.get_platform_id("youtube_music") == "dQw4w9WgXcQ"


class TestPlaylist:
    """Tests for Playlist model."""

    def test_create_playlist_minimal(self):
        """Test creating a playlist with minimal fields."""
        playlist = Playlist(name="My Playlist")
        assert playlist.name == "My Playlist"
        assert playlist.songs == []
        assert playlist.song_count is None

    def test_create_playlist_full(self, sample_playlist):
        """Test creating a playlist with all fields."""
        assert sample_playlist.name == "My Favorites"
        assert sample_playlist.description == "Best songs ever"
        assert len(sample_playlist.songs) == 1
        assert sample_playlist.song_count == 1
        assert sample_playlist.owner == "user123"


class TestLikeStatus:
    """Tests for LikeStatus enum."""

    def test_like_status_values(self):
        """Test LikeStatus enum values."""
        assert LikeStatus.LIKED.value == "liked"
        assert LikeStatus.DISLIKED.value == "disliked"
        assert LikeStatus.NEUTRAL.value == "neutral"

    def test_from_youtube_like(self):
        """Test converting YouTube LIKE status."""
        assert LikeStatus.from_youtube("LIKE") == LikeStatus.LIKED

    def test_from_youtube_dislike(self):
        """Test converting YouTube DISLIKE status."""
        assert LikeStatus.from_youtube("DISLIKE") == LikeStatus.DISLIKED

    def test_from_youtube_indifferent(self):
        """Test converting YouTube INDIFFERENT status."""
        assert LikeStatus.from_youtube("INDIFFERENT") == LikeStatus.NEUTRAL

    def test_from_youtube_none(self):
        """Test converting None YouTube status."""
        assert LikeStatus.from_youtube(None) == LikeStatus.NEUTRAL

    def test_from_youtube_unknown(self):
        """Test converting unknown YouTube status."""
        assert LikeStatus.from_youtube("UNKNOWN") == LikeStatus.NEUTRAL

    def test_to_youtube_liked(self):
        """Test converting LIKED to YouTube format."""
        assert LikeStatus.LIKED.to_youtube() == "LIKE"

    def test_to_youtube_disliked(self):
        """Test converting DISLIKED to YouTube format."""
        assert LikeStatus.DISLIKED.to_youtube() == "DISLIKE"

    def test_to_youtube_neutral(self):
        """Test converting NEUTRAL to YouTube format."""
        assert LikeStatus.NEUTRAL.to_youtube() == "INDIFFERENT"


class TestSyncResult:
    """Tests for SyncResult model."""

    def test_create_sync_result(self):
        """Test creating a SyncResult."""
        result = SyncResult(
            source_platform="spotify",
            target_platform="youtube_music"
        )
        assert result.source_platform == "spotify"
        assert result.target_platform == "youtube_music"
        assert result.songs_synced == []
        assert result.songs_already_present == []
        assert result.songs_not_found == []
        assert result.songs_failed == []

    def test_total_processed(self, sample_songs_list):
        """Test total_processed property."""
        result = SyncResult(
            source_platform="spotify",
            target_platform="youtube_music",
            songs_synced=sample_songs_list[:2],
            songs_already_present=sample_songs_list[2:3],
            songs_not_found=sample_songs_list[3:4],
            songs_failed=[(sample_songs_list[4], "Error")]
        )
        assert result.total_processed == 5

    def test_success_rate(self, sample_songs_list):
        """Test success_rate property."""
        result = SyncResult(
            source_platform="spotify",
            target_platform="youtube_music",
            songs_synced=sample_songs_list[:3],  # 3 synced
            songs_already_present=sample_songs_list[3:4],  # 1 already present
            songs_not_found=[sample_songs_list[4]],  # 1 not found
        )
        # 4 successful out of 5 = 80%
        assert result.success_rate == 80.0

    def test_success_rate_empty(self):
        """Test success_rate with no songs."""
        result = SyncResult(
            source_platform="spotify",
            target_platform="youtube_music"
        )
        assert result.success_rate == 0.0

    def test_summary(self, sample_songs_list):
        """Test summary method."""
        result = SyncResult(
            source_platform="spotify",
            target_platform="youtube_music",
            songs_synced=sample_songs_list[:2],
            songs_not_found=[sample_songs_list[2]]
        )
        summary = result.summary()
        assert "spotify" in summary
        assert "youtube_music" in summary
        assert "2" in summary  # synced count


class TestMatchResult:
    """Tests for MatchResult model."""

    def test_create_match_result_found(self, sample_song):
        """Test creating a MatchResult when match found."""
        matched = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            platform_ids={"youtube_music": "dQw4w9WgXcQ"}
        )
        result = MatchResult(
            source_song=sample_song,
            matched_song=matched,
            confidence=0.95,
            match_method="exact"
        )
        assert result.source_song == sample_song
        assert result.matched_song == matched
        assert result.confidence == 0.95
        assert result.match_method == "exact"

    def test_create_match_result_not_found(self, sample_song):
        """Test creating a MatchResult when no match found."""
        result = MatchResult(
            source_song=sample_song,
            matched_song=None,
            confidence=0.0,
            match_method="not_found"
        )
        assert result.matched_song is None
        assert result.confidence == 0.0
        assert result.match_method == "not_found"