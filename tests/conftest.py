"""
Pytest configuration and shared fixtures for Music Sync tests.
"""

import pytest
from datetime import date
from unittest.mock import Mock, MagicMock

from music_sync.core.models import (
    Song, Artist, Album, Playlist,
    LikeStatus, SyncResult, MatchResult, PlatformIds
)


# =============================================================================
# Sample Data Fixtures
# =============================================================================

@pytest.fixture
def sample_artist() -> Artist:
    """Create a sample artist."""
    return Artist(
        name="Rick Astley",
        platform_ids={"spotify": "0gxyHStUsqpMadRV0Di1Qt"}
    )


@pytest.fixture
def sample_album(sample_artist) -> Album:
    """Create a sample album."""
    return Album(
        name="Whenever You Need Somebody",
        artists=[sample_artist],
        release_date=date(1987, 11, 12),
        platform_ids={"spotify": "6N9PS4QXF1D0OWPk0Sxtb4"}
    )


@pytest.fixture
def sample_song(sample_artist, sample_album) -> Song:
    """Create a sample song with full metadata."""
    return Song(
        title="Never Gonna Give You Up",
        artists=[sample_artist],
        album=sample_album,
        duration_ms=213573,
        isrc="GBARL9300135",
        platform_ids={"spotify": "4uLU6hMCjMI75M1A2tKUQC"},
        like_status=LikeStatus.LIKED,
        explicit=False,
        thumbnail_url="https://i.scdn.co/image/abc123"
    )


@pytest.fixture
def sample_song_minimal() -> Song:
    """Create a minimal song with only required fields."""
    return Song(
        title="Test Song",
        artists=[Artist(name="Test Artist")]
    )


@pytest.fixture
def sample_playlist(sample_song) -> Playlist:
    """Create a sample playlist."""
    return Playlist(
        name="My Favorites",
        description="Best songs ever",
        songs=[sample_song],
        song_count=1,
        owner="user123",
        platform_ids={"spotify": "37i9dQZF1DXcBWIGoYBM5M"},
        thumbnail_url="https://i.scdn.co/image/playlist123"
    )


@pytest.fixture
def sample_songs_list() -> list[Song]:
    """Create a list of sample songs for batch testing."""
    return [
        Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            isrc="GBARL9300135",
            platform_ids={"spotify": "4uLU6hMCjMI75M1A2tKUQC"}
        ),
        Song(
            title="Bohemian Rhapsody",
            artists=[Artist(name="Queen")],
            isrc="GBUM71029604",
            platform_ids={"spotify": "3z8h0TU7ReDPLIbEnYhWZb"}
        ),
        Song(
            title="Billie Jean",
            artists=[Artist(name="Michael Jackson")],
            isrc="USSM18200116",
            platform_ids={"spotify": "5ChkMS8OtdzJeqyybCc9R5"}
        ),
        Song(
            title="Hotel California",
            artists=[Artist(name="Eagles")],
            isrc="USEE10001261",
            platform_ids={"spotify": "40riOy7x9W7GXjyGp4pjAv"}
        ),
        Song(
            title="Stairway to Heaven",
            artists=[Artist(name="Led Zeppelin")],
            isrc="USAT20902101",
            platform_ids={"spotify": "5CQ30WqJwcep0pYcV4AMNc"}
        ),
    ]


# =============================================================================
# Mock Service Fixtures
# =============================================================================

@pytest.fixture
def mock_music_service():
    """Create a mock MusicService for testing."""
    service = Mock()
    service.name = "MockService"
    service.is_authenticated = True

    # Default return values
    service.get_liked_songs.return_value = []
    service.search_songs.return_value = []
    service.like_song.return_value = True
    service.unlike_song.return_value = True
    service.get_playlists.return_value = []

    return service


@pytest.fixture
def mock_spotify_service(sample_songs_list):
    """Create a mock Spotify service with sample data."""
    service = Mock()
    service.name = "Spotify"
    service.is_authenticated = True
    service.get_liked_songs.return_value = sample_songs_list
    service.search_songs.return_value = sample_songs_list[:2]
    service.like_song.return_value = True
    service.unlike_song.return_value = True
    service.get_playlists.return_value = []
    return service


@pytest.fixture
def mock_youtube_service():
    """Create a mock YouTube Music service."""
    service = Mock()
    service.name = "YouTube Music"
    service.is_authenticated = True
    service.get_liked_songs.return_value = []
    service.like_song.return_value = True
    service.unlike_song.return_value = True
    service.get_playlists.return_value = []

    # Search returns YouTube versions of songs
    def mock_search(query, limit=10):
        if "Rick Astley" in query or "Never Gonna" in query:
            return [Song(
                title="Never Gonna Give You Up",
                artists=[Artist(name="Rick Astley")],
                platform_ids={"youtube_music": "dQw4w9WgXcQ"}
            )]
        elif "Queen" in query or "Bohemian" in query:
            return [Song(
                title="Bohemian Rhapsody",
                artists=[Artist(name="Queen")],
                platform_ids={"youtube_music": "fJ9rUzIMcZQ"}
            )]
        return []

    service.search_songs.side_effect = mock_search
    return service


# =============================================================================
# Auth Mock Fixtures
# =============================================================================

@pytest.fixture
def mock_spotify_auth():
    """Create a mock Spotify auth handler."""
    auth = Mock()
    auth.is_authenticated = True
    auth.access_token = "mock_access_token"
    auth.authenticate.return_value = None
    auth.refresh_token_if_needed.return_value = None
    return auth


@pytest.fixture
def mock_youtube_auth():
    """Create a mock YouTube Music auth handler."""
    auth = Mock()
    auth.is_authenticated = True
    auth.get_client.return_value = Mock()
    auth.authenticate.return_value = None
    auth.authenticate_browser.return_value = None
    return auth


# =============================================================================
# API Response Fixtures
# =============================================================================

@pytest.fixture
def spotify_track_response() -> dict:
    """Sample Spotify API track response."""
    return {
        "id": "4uLU6hMCjMI75M1A2tKUQC",
        "name": "Never Gonna Give You Up",
        "artists": [
            {"id": "0gxyHStUsqpMadRV0Di1Qt", "name": "Rick Astley"}
        ],
        "album": {
            "id": "6N9PS4QXF1D0OWPk0Sxtb4",
            "name": "Whenever You Need Somebody",
            "images": [{"url": "https://i.scdn.co/image/abc", "height": 300}]
        },
        "duration_ms": 213573,
        "explicit": False,
        "external_ids": {"isrc": "GBARL9300135"}
    }


@pytest.fixture
def youtube_track_response() -> dict:
    """Sample YouTube Music API track response."""
    return {
        "videoId": "dQw4w9WgXcQ",
        "title": "Never Gonna Give You Up",
        "artists": [
            {"id": "UCuAXFkgsw1L7xaCfnd5JJOw", "name": "Rick Astley"}
        ],
        "album": {
            "id": "MPREb_abc123",
            "name": "Whenever You Need Somebody"
        },
        "duration": "3:33",
        "duration_seconds": 213,
        "likeStatus": "LIKE",
        "thumbnails": [{"url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/default.jpg"}]
    }


@pytest.fixture
def spotify_liked_songs_response(spotify_track_response) -> dict:
    """Sample Spotify liked songs API response."""
    return {
        "items": [
            {
                "added_at": "2024-01-15T12:00:00Z",
                "track": spotify_track_response
            }
        ],
        "total": 1,
        "limit": 50,
        "offset": 0,
        "next": None
    }