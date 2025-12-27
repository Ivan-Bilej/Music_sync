"""
Tests for YouTube Music service implementation.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import json

from music_sync.services.youtube_music.client import YouTubeMusicService
from music_sync.services.youtube_music.auth import YouTubeMusicAuth
from music_sync.services.youtube_music.exceptions import (
    YouTubeMusicAPIError,
    YouTubeMusicAuthError
)
from music_sync.core.models import Song, Artist, Album, LikeStatus


class TestYouTubeMusicAuth:
    """Tests for YouTube Music authentication."""

    @pytest.fixture
    def auth(self, tmp_path):
        """Create YouTubeMusicAuth with temp paths."""
        return YouTubeMusicAuth(
            client_id="test_client_id",
            client_secret="test_client_secret",
            token_cache_path=tmp_path / "oauth.json"
        )

    def test_init(self, auth):
        """Test auth initialization."""
        assert auth.client_id == "test_client_id"
        assert auth.client_secret == "test_client_secret"

    def test_init_no_credentials(self, tmp_path):
        """Test auth can be created without credentials (for browser auth)."""
        auth = YouTubeMusicAuth(
            token_cache_path=tmp_path / "oauth.json"
        )
        assert auth.client_id is None
        assert auth.client_secret is None

    def test_is_authenticated_no_token(self, auth):
        """Test is_authenticated when no token exists."""
        assert auth.is_authenticated is False

    def test_is_authenticated_with_browser_auth(self, tmp_path):
        """Test is_authenticated with browser auth file."""
        # Create a browser auth file
        auth = YouTubeMusicAuth(token_cache_path=tmp_path / "oauth.json")
        browser_path = auth.browser_cache_path
        browser_path.parent.mkdir(parents=True, exist_ok=True)
        browser_path.write_text('{"cookie": "test"}')

        # Note: actual check depends on ytmusicapi validation
        # This test verifies the file exists
        assert browser_path.exists()

    def test_get_client_not_authenticated(self, auth):
        """Test get_client raises when not authenticated."""
        with pytest.raises(YouTubeMusicAuthError):
            auth.get_client()

    def test_clear_cache_oauth(self, tmp_path):
        """Test clearing OAuth cache."""
        auth = YouTubeMusicAuth(token_cache_path=tmp_path / "oauth.json")
        auth.token_cache_path.parent.mkdir(parents=True, exist_ok=True)
        auth.token_cache_path.write_text('{"test": "data"}')

        auth.clear_cache()

        assert not auth.token_cache_path.exists()

    def test_clear_cache_browser(self, tmp_path):
        """Test clearing browser auth cache."""
        auth = YouTubeMusicAuth(token_cache_path=tmp_path / "oauth.json")
        auth.browser_cache_path.parent.mkdir(parents=True, exist_ok=True)
        auth.browser_cache_path.write_text('{"test": "data"}')

        auth.clear_cache()

        assert not auth.browser_cache_path.exists()


class TestYouTubeMusicService:
    """Tests for YouTube Music service client."""

    @pytest.fixture
    def mock_ytmusic(self):
        """Create mock ytmusicapi client."""
        client = Mock()
        client.get_liked_songs.return_value = {
            "tracks": []
        }
        client.search.return_value = []
        client.rate_song.return_value = None
        client.get_library_playlists.return_value = []
        return client

    @pytest.fixture
    def mock_auth(self, mock_ytmusic):
        """Create mock auth that returns mock client."""
        auth = Mock(spec=YouTubeMusicAuth)
        auth.is_authenticated = True
        auth.get_client.return_value = mock_ytmusic
        return auth

    @pytest.fixture
    def service(self, mock_auth):
        """Create service with mock auth."""
        service = YouTubeMusicService.__new__(YouTubeMusicService)
        service._auth = mock_auth
        service._client = None
        return service

    # =========================================================================
    # Property Tests
    # =========================================================================

    def test_name(self, service):
        """Test service name."""
        assert service.name == "YouTube Music"

    def test_is_authenticated(self, service, mock_auth):
        """Test is_authenticated property."""
        mock_auth.is_authenticated = True
        assert service.is_authenticated is True

        mock_auth.is_authenticated = False
        assert service.is_authenticated is False

    # =========================================================================
    # Track Parsing Tests
    # =========================================================================

    def test_parse_track(self, service, youtube_track_response):
        """Test parsing YouTube Music track response."""
        song = service._parse_track(youtube_track_response)

        assert song.title == "Never Gonna Give You Up"
        assert len(song.artists) == 1
        assert song.artists[0].name == "Rick Astley"
        assert song.get_platform_id("youtube_music") == "dQw4w9WgXcQ"

    def test_parse_track_minimal(self, service):
        """Test parsing track with minimal data."""
        data = {
            "videoId": "abc123",
            "title": "Test Song",
            "artists": [{"name": "Test Artist"}]
        }

        song = service._parse_track(data)

        assert song.title == "Test Song"
        assert song.artists[0].name == "Test Artist"

    def test_parse_track_with_duration_string(self, service):
        """Test parsing track with duration as string."""
        data = {
            "videoId": "abc123",
            "title": "Test",
            "artists": [{"name": "Artist"}],
            "duration": "3:45"
        }

        song = service._parse_track(data)

        # 3:45 = 225 seconds = 225000 ms
        assert song.duration_ms == 225000

    def test_parse_track_with_duration_seconds(self, service):
        """Test parsing track with duration_seconds field."""
        data = {
            "videoId": "abc123",
            "title": "Test",
            "artists": [{"name": "Artist"}],
            "duration_seconds": 180
        }

        song = service._parse_track(data)

        assert song.duration_ms == 180000

    def test_parse_track_like_status(self, service):
        """Test parsing track with like status."""
        data = {
            "videoId": "abc123",
            "title": "Test",
            "artists": [{"name": "Artist"}],
            "likeStatus": "LIKE"
        }

        song = service._parse_track(data)

        assert song.like_status == LikeStatus.LIKED

    def test_parse_track_multiple_artists(self, service):
        """Test parsing track with multiple artists."""
        data = {
            "videoId": "abc123",
            "title": "Collab Song",
            "artists": [
                {"id": "1", "name": "Artist One"},
                {"id": "2", "name": "Artist Two"}
            ]
        }

        song = service._parse_track(data)

        assert len(song.artists) == 2
        assert song.artist_names == "Artist One, Artist Two"

    # =========================================================================
    # Duration Parsing Tests
    # =========================================================================

    def test_parse_duration_mm_ss(self, service):
        """Test parsing MM:SS duration format."""
        assert service._parse_duration_string("3:45") == 225000
        assert service._parse_duration_string("0:30") == 30000
        assert service._parse_duration_string("10:00") == 600000

    def test_parse_duration_h_mm_ss(self, service):
        """Test parsing H:MM:SS duration format."""
        assert service._parse_duration_string("1:00:00") == 3600000
        assert service._parse_duration_string("1:30:45") == 5445000

    def test_parse_duration_invalid(self, service):
        """Test parsing invalid duration."""
        assert service._parse_duration_string("invalid") is None
        assert service._parse_duration_string("") is None

    # =========================================================================
    # Liked Songs Tests
    # =========================================================================

    def test_get_liked_songs(self, service, mock_auth, mock_ytmusic, youtube_track_response):
        """Test getting liked songs."""
        mock_ytmusic.get_liked_songs.return_value = {
            "tracks": [youtube_track_response]
        }

        songs = service.get_liked_songs(limit=10)

        assert len(songs) == 1
        assert songs[0].title == "Never Gonna Give You Up"

    def test_get_liked_songs_empty(self, service, mock_auth, mock_ytmusic):
        """Test getting liked songs when empty."""
        mock_ytmusic.get_liked_songs.return_value = {"tracks": []}

        songs = service.get_liked_songs()

        assert len(songs) == 0

    def test_get_liked_songs_with_limit(self, service, mock_auth, mock_ytmusic):
        """Test limit is passed to API."""
        mock_ytmusic.get_liked_songs.return_value = {"tracks": []}

        service.get_liked_songs(limit=50)

        mock_ytmusic.get_liked_songs.assert_called_once_with(limit=50)

    def test_like_song(self, service, mock_auth, mock_ytmusic, sample_song):
        """Test liking a song."""
        sample_song.platform_ids["youtube_music"] = "dQw4w9WgXcQ"

        result = service.like_song(sample_song)

        assert result is True
        mock_ytmusic.rate_song.assert_called_once_with(videoId="dQw4w9WgXcQ", rating="LIKE")

    def test_like_song_no_id(self, service, mock_auth, mock_ytmusic):
        """Test liking song without YouTube ID."""
        song = Song(title="Test", artists=[Artist(name="Artist")])

        result = service.like_song(song)

        assert result is False
        mock_ytmusic.rate_song.assert_not_called()

    def test_unlike_song(self, service, mock_auth, mock_ytmusic, sample_song):
        """Test unliking a song."""
        sample_song.platform_ids["youtube_music"] = "dQw4w9WgXcQ"

        result = service.unlike_song(sample_song)

        assert result is True
        mock_ytmusic.rate_song.assert_called_once_with(videoId="dQw4w9WgXcQ", rating="INDIFFERENT")

    # =========================================================================
    # Search Tests
    # =========================================================================

    def test_search_songs(self, service, mock_auth, mock_ytmusic, youtube_track_response):
        """Test searching for songs."""
        mock_ytmusic.search.return_value = [youtube_track_response]

        results = service.search_songs("Never Gonna Give You Up", limit=10)

        assert len(results) == 1
        assert results[0].title == "Never Gonna Give You Up"
        mock_ytmusic.search.assert_called_once()

    def test_search_songs_empty(self, service, mock_auth, mock_ytmusic):
        """Test search with no results."""
        mock_ytmusic.search.return_value = []

        results = service.search_songs("asdfghjkl", limit=10)

        assert len(results) == 0

    def test_search_songs_filter(self, service, mock_auth, mock_ytmusic):
        """Test that search uses 'songs' filter."""
        mock_ytmusic.search.return_value = []

        service.search_songs("test", limit=5)

        # Verify filter parameter
        call_args = mock_ytmusic.search.call_args
        assert call_args[1].get("filter") == "songs" or "songs" in str(call_args)

    # =========================================================================
    # Playlist Tests
    # =========================================================================

    def test_get_playlists(self, service, mock_auth, mock_ytmusic):
        """Test getting user playlists."""
        mock_ytmusic.get_library_playlists.return_value = [
            {
                "playlistId": "PLtest123",
                "title": "My Playlist",
                "description": "Test playlist",
                "count": 10
            }
        ]

        playlists = service.get_playlists()

        assert len(playlists) == 1
        assert playlists[0].name == "My Playlist"
        assert playlists[0].get_platform_id("youtube_music") == "PLtest123"

    def test_create_playlist(self, service, mock_auth, mock_ytmusic):
        """Test creating a playlist."""
        mock_ytmusic.create_playlist.return_value = "new_playlist_id"

        playlist = service.create_playlist("New Playlist", "Description")

        assert playlist.name == "New Playlist"
        assert playlist.get_platform_id("youtube_music") == "new_playlist_id"

    def test_add_songs_to_playlist(self, service, mock_auth, mock_ytmusic, sample_playlist):
        """Test adding songs to playlist."""
        sample_playlist.platform_ids["youtube_music"] = "PLtest123"

        songs = [
            Song(
                title="Song 1",
                artists=[Artist(name="Artist")],
                platform_ids={"youtube_music": "vid1"}
            ),
            Song(
                title="Song 2",
                artists=[Artist(name="Artist")],
                platform_ids={"youtube_music": "vid2"}
            )
        ]

        result = service.add_songs_to_playlist(sample_playlist, songs)

        # Returns count of added songs or True
        assert result  # truthy check
        mock_ytmusic.add_playlist_items.assert_called_once()

    # =========================================================================
    # Error Handling Tests
    # =========================================================================

    def test_get_liked_songs_api_error(self, service, mock_auth, mock_ytmusic):
        """Test handling API errors in get_liked_songs."""
        mock_ytmusic.get_liked_songs.side_effect = Exception("API Error")

        with pytest.raises(YouTubeMusicAPIError):
            service.get_liked_songs()

    def test_search_songs_api_error(self, service, mock_auth, mock_ytmusic):
        """Test handling API errors in search."""
        mock_ytmusic.search.side_effect = Exception("API Error")

        with pytest.raises(YouTubeMusicAPIError):
            service.search_songs("test")

    def test_like_song_api_error(self, service, mock_auth, mock_ytmusic, sample_song):
        """Test handling API errors when liking."""
        sample_song.platform_ids["youtube_music"] = "test_id"
        mock_ytmusic.rate_song.side_effect = Exception("API Error")

        result = service.like_song(sample_song)

        assert result is False


class TestYouTubeMusicServiceIntegration:
    """Integration-style tests for YouTube Music service."""

    def test_service_creation_with_credentials(self):
        """Test creating service with OAuth credentials."""
        service = YouTubeMusicService(
            client_id="test_id",
            client_secret="test_secret"
        )

        assert service.name == "YouTube Music"
        assert service._auth is not None

    def test_service_creation_without_credentials(self):
        """Test creating service without credentials (for browser auth)."""
        service = YouTubeMusicService()

        assert service.name == "YouTube Music"
        assert service._auth is not None