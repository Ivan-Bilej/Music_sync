"""
Tests for Spotify service implementation.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import json

from music_sync.services.spotify.client import SpotifyService
from music_sync.services.spotify.auth import SpotifyAuth
from music_sync.services.spotify.exceptions import SpotifyAPIError, SpotifyAuthError
from music_sync.core.models import Song, Artist, Album, LikeStatus


class TestSpotifyAuth:
    """Tests for Spotify authentication."""

    @pytest.fixture
    def auth(self, tmp_path):
        """Create SpotifyAuth with temp token path."""
        return SpotifyAuth(
            client_id="test_client_id",
            redirect_uri="http://127.0.0.1:8888/callback",
            token_cache_path=tmp_path / "token.json"
        )

    def test_init(self, auth):
        """Test auth initialization."""
        assert auth.client_id == "test_client_id"
        assert auth.redirect_uri == "http://127.0.0.1:8888/callback"

    def test_is_authenticated_no_token(self, auth):
        """Test is_authenticated when no token exists."""
        assert auth.is_authenticated is False

    def test_is_authenticated_with_token(self, auth, tmp_path):
        """Test is_authenticated with valid token."""
        token_data = {
            "access_token": "test_access_token",
            "refresh_token": "test_refresh_token",
            "expires_at": 9999999999  # Far future
        }
        token_path = tmp_path / "token.json"
        token_path.write_text(json.dumps(token_data))

        auth_with_token = SpotifyAuth(
            client_id="test",
            token_cache_path=token_path
        )

        assert auth_with_token.is_authenticated is True

    def test_generate_pkce_verifier(self, auth):
        """Test PKCE verifier generation."""
        verifier = auth._generate_code_verifier()
        assert len(verifier) >= 43
        assert len(verifier) <= 128

    def test_generate_pkce_challenge(self, auth):
        """Test PKCE challenge generation."""
        verifier = "test_verifier_string_that_is_long_enough_for_pkce"
        challenge = auth._generate_code_challenge(verifier)
        assert challenge is not None
        assert len(challenge) > 0

    def test_clear_cache(self, auth, tmp_path):
        """Test clearing token cache."""
        token_path = tmp_path / "token.json"
        token_path.write_text('{"test": "data"}')

        auth_with_cache = SpotifyAuth(
            client_id="test",
            token_cache_path=token_path
        )
        auth_with_cache.clear_cache()

        assert not token_path.exists()


class TestSpotifyService:
    """Tests for Spotify service client."""

    @pytest.fixture
    def mock_auth(self):
        """Create mock auth."""
        auth = Mock(spec=SpotifyAuth)
        auth.is_authenticated = True
        auth.access_token = "test_access_token"
        auth.get_auth_header.return_value = {"Authorization": "Bearer test_access_token"}
        return auth

    @pytest.fixture
    def service(self, mock_auth):
        """Create service with mock auth."""
        svc = SpotifyService(client_id="test_id", auth=mock_auth)
        return svc

    # =========================================================================
    # Property Tests
    # =========================================================================

    def test_name(self, service):
        """Test service name."""
        assert service.name == "Spotify"

    def test_is_authenticated(self, service, mock_auth):
        """Test is_authenticated property."""
        mock_auth.is_authenticated = True
        assert service.is_authenticated is True

        mock_auth.is_authenticated = False
        assert service.is_authenticated is False

    # =========================================================================
    # Track Parsing Tests
    # =========================================================================

    def test_parse_track(self, service, spotify_track_response):
        """Test parsing Spotify track response."""
        song = service._parse_track(spotify_track_response)

        assert song.title == "Never Gonna Give You Up"
        assert len(song.artists) == 1
        assert song.artists[0].name == "Rick Astley"
        assert song.album.name == "Whenever You Need Somebody"
        assert song.duration_ms == 213573
        assert song.isrc == "GBARL9300135"
        assert song.get_platform_id("spotify") == "4uLU6hMCjMI75M1A2tKUQC"

    def test_parse_track_minimal(self, service):
        """Test parsing track with minimal data."""
        data = {
            "id": "abc123",
            "name": "Test Song",
            "artists": [{"name": "Test Artist"}]
        }

        song = service._parse_track(data)

        assert song.title == "Test Song"
        assert song.artists[0].name == "Test Artist"

    def test_parse_track_multiple_artists(self, service):
        """Test parsing track with multiple artists."""
        data = {
            "id": "abc123",
            "name": "Collaboration",
            "artists": [
                {"id": "1", "name": "Artist One"},
                {"id": "2", "name": "Artist Two"},
                {"id": "3", "name": "Artist Three"}
            ]
        }

        song = service._parse_track(data)

        assert len(song.artists) == 3
        assert song.artist_names == "Artist One, Artist Two, Artist Three"

    # =========================================================================
    # Liked Songs Tests
    # =========================================================================

    @patch.object(SpotifyService, "_api_request")
    def test_get_liked_songs(self, mock_api, service, spotify_liked_songs_response):
        """Test getting liked songs."""
        mock_api.return_value = spotify_liked_songs_response

        songs = service.get_liked_songs(limit=10)

        assert len(songs) == 1
        assert songs[0].title == "Never Gonna Give You Up"

    @patch.object(SpotifyService, "_api_request")
    def test_get_liked_songs_pagination(self, mock_api, service):
        """Test pagination when getting liked songs."""
        # First page
        page1 = {
            "items": [{"track": {"id": "1", "name": "Song 1", "artists": [{"name": "Artist"}]}}],
            "next": "http://api.spotify.com/page2",
            "total": 2
        }
        # Second page
        page2 = {
            "items": [{"track": {"id": "2", "name": "Song 2", "artists": [{"name": "Artist"}]}}],
            "next": None,
            "total": 2
        }

        mock_api.side_effect = [page1, page2]

        songs = service.get_liked_songs(limit=10)

        assert len(songs) == 2

    @patch.object(SpotifyService, "_api_request")
    def test_like_song(self, mock_api, service):
        """Test liking a song."""
        mock_api.return_value = None
        song = Song(
            title="Test",
            artists=[Artist(name="Artist")],
            platform_ids={"spotify": "test_id"}
        )

        result = service.like_song(song)

        assert result is True
        mock_api.assert_called()

    @patch.object(SpotifyService, "_api_request")
    def test_unlike_song(self, mock_api, service):
        """Test unliking a song."""
        mock_api.return_value = None
        song = Song(
            title="Test",
            artists=[Artist(name="Artist")],
            platform_ids={"spotify": "test_id"}
        )

        result = service.unlike_song(song)

        assert result is True

    # =========================================================================
    # Search Tests
    # =========================================================================

    @patch.object(SpotifyService, "_api_request")
    def test_search_songs(self, mock_api, service, spotify_track_response):
        """Test searching for songs."""
        mock_api.return_value = {
            "tracks": {
                "items": [spotify_track_response]
            }
        }

        results = service.search_songs("Never Gonna Give You Up", limit=10)

        assert len(results) == 1
        assert results[0].title == "Never Gonna Give You Up"

    @patch.object(SpotifyService, "_api_request")
    def test_search_songs_empty(self, mock_api, service):
        """Test search with no results."""
        mock_api.return_value = {"tracks": {"items": []}}

        results = service.search_songs("asdfghjkl", limit=10)

        assert len(results) == 0

    # =========================================================================
    # Playlist Tests
    # =========================================================================

    @patch.object(SpotifyService, "_api_request")
    def test_get_playlists(self, mock_api, service):
        """Test getting user playlists."""
        mock_api.return_value = {
            "items": [
                {
                    "id": "playlist1",
                    "name": "My Playlist",
                    "description": "Test playlist",
                    "tracks": {"total": 10}
                }
            ]
        }

        playlists = service.get_playlists()

        assert len(playlists) == 1
        assert playlists[0].name == "My Playlist"

    @patch.object(SpotifyService, "_api_request")
    def test_create_playlist(self, mock_api, service):
        """Test creating a playlist."""
        mock_api.return_value = {
            "id": "new_playlist_id",
            "name": "New Playlist",
            "description": "Test description"
        }

        playlist = service.create_playlist("New Playlist", "Test description")

        assert playlist.name == "New Playlist"
        assert playlist.get_platform_id("spotify") == "new_playlist_id"

    # =========================================================================
    # ISRC Tests
    # =========================================================================

    @patch.object(SpotifyService, "_api_request")
    def test_get_song_by_isrc(self, mock_api, service, spotify_track_response):
        """Test finding song by ISRC."""
        mock_api.return_value = {
            "tracks": {
                "items": [spotify_track_response]
            }
        }

        song = service.get_song_by_isrc("GBARL9300135")

        assert song is not None
        assert song.isrc == "GBARL9300135"

    @patch.object(SpotifyService, "_api_request")
    def test_get_song_by_isrc_not_found(self, mock_api, service):
        """Test ISRC lookup when not found."""
        mock_api.return_value = {"tracks": {"items": []}}

        song = service.get_song_by_isrc("INVALID_ISRC")

        assert song is None


class TestSpotifyServiceIntegration:
    """Integration-style tests for Spotify service."""

    def test_service_creation(self):
        """Test creating service with client ID."""
        service = SpotifyService(client_id="test_client_id")

        assert service.name == "Spotify"
        assert service._auth is not None