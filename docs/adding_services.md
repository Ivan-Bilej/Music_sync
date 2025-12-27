# Adding New Services

This guide explains how to add support for a new music platform (e.g., Apple Music, Tidal, Deezer, Amazon Music).

## Overview

To add a new service, you need to:

1. Create a service directory with the required files
2. Implement the `MusicService` interface
3. Handle authentication
4. Map API responses to common models
5. Export and register the service
6. Add CLI commands

## Directory Structure

Create a new directory under `services/`:

```
src/music_sync/services/
├── base.py                    # MusicService interface
├── spotify/                   # Existing
├── youtube_music/             # Existing
└── your_service/              # New service
    ├── __init__.py            # Exports
    ├── auth.py                # Authentication
    ├── client.py              # MusicService implementation
    ├── constants.py           # API URLs, limits, etc.
    └── exceptions.py          # Service-specific errors
```

## Step 1: Define Constants

`your_service/constants.py`:

```python
"""
Constants for Your Service API.
"""

# API Configuration
API_BASE_URL = "https://api.yourservice.com/v1"
AUTH_URL = "https://yourservice.com/authorize"
TOKEN_URL = "https://api.yourservice.com/oauth/token"

# Platform identifier (used in platform_ids dict)
PLATFORM_NAME = "your_service"

# API Limits
DEFAULT_LIBRARY_LIMIT = 1000
MAX_SEARCH_LIMIT = 50
API_PAGE_SIZE = 50

# OAuth Scopes (if applicable)
SCOPES = [
    "user-library-read",
    "user-library-modify",
    "playlist-read",
    "playlist-modify",
]

# Rate Limiting
RATE_LIMIT_REQUESTS = 100
RATE_LIMIT_WINDOW = 60  # seconds
```

## Step 2: Create Exceptions

`your_service/exceptions.py`:

```python
"""
Exceptions for Your Service.
"""

class YourServiceError(Exception):
    """Base exception for Your Service."""
    pass


class YourServiceAuthError(YourServiceError):
    """Authentication-related errors."""
    pass


class YourServiceAPIError(YourServiceError):
    """API request errors."""
    
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code
```

## Step 3: Implement Authentication

`your_service/auth.py`:

```python
"""
Authentication for Your Service.
"""

import json
from pathlib import Path
from datetime import datetime, timedelta

import requests

from .constants import AUTH_URL, TOKEN_URL, SCOPES
from .exceptions import YourServiceAuthError


class YourServiceAuth:
    """
    Handles OAuth authentication for Your Service.
    """
    
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        token_cache_path: str | Path | None = None,
    ):
        self.client_id = client_id
        self.client_secret = client_secret
        
        if token_cache_path is None:
            token_cache_path = Path.home() / ".music_sync" / "your_service_token.json"
        self.token_cache_path = Path(token_cache_path)
        
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._expires_at: datetime | None = None
    
    @property
    def is_authenticated(self) -> bool:
        """Check if we have valid credentials."""
        self._load_cached_token()
        return self._access_token is not None
    
    @property
    def access_token(self) -> str:
        """Get valid access token, refreshing if needed."""
        self._load_cached_token()
        
        if self._access_token is None:
            raise YourServiceAuthError("Not authenticated")
        
        # Refresh if expired
        if self._expires_at and datetime.now() >= self._expires_at:
            self._refresh_access_token()
        
        return self._access_token
    
    def authenticate(self) -> None:
        """
        Run OAuth authentication flow.
        
        Implement based on service's OAuth flow:
        - Authorization Code (browser redirect)
        - Device Code (TV/device flow)
        - Client Credentials (server-to-server)
        """
        # Example: Authorization Code flow
        # 1. Generate auth URL
        # 2. Open browser or print URL
        # 3. Start local server to catch redirect
        # 4. Exchange code for tokens
        # 5. Save tokens
        
        raise NotImplementedError("Implement OAuth flow for your service")
    
    def _refresh_access_token(self) -> None:
        """Refresh the access token using refresh token."""
        if not self._refresh_token:
            raise YourServiceAuthError("No refresh token available")
        
        response = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": self._refresh_token,
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            }
        )
        
        if response.status_code != 200:
            raise YourServiceAuthError(f"Token refresh failed: {response.text}")
        
        data = response.json()
        self._update_tokens(data)
    
    def _update_tokens(self, data: dict) -> None:
        """Update tokens from API response."""
        self._access_token = data["access_token"]
        self._refresh_token = data.get("refresh_token", self._refresh_token)
        
        expires_in = data.get("expires_in", 3600)
        self._expires_at = datetime.now() + timedelta(seconds=expires_in - 60)
        
        self._save_token_cache()
    
    def _load_cached_token(self) -> None:
        """Load token from cache file."""
        if self._access_token:
            return
        
        if not self.token_cache_path.exists():
            return
        
        try:
            with open(self.token_cache_path) as f:
                data = json.load(f)
            
            self._access_token = data.get("access_token")
            self._refresh_token = data.get("refresh_token")
            
            if "expires_at" in data:
                self._expires_at = datetime.fromisoformat(data["expires_at"])
        except (json.JSONDecodeError, OSError):
            pass
    
    def _save_token_cache(self) -> None:
        """Save tokens to cache file."""
        self.token_cache_path.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            "access_token": self._access_token,
            "refresh_token": self._refresh_token,
            "expires_at": self._expires_at.isoformat() if self._expires_at else None,
        }
        
        with open(self.token_cache_path, "w") as f:
            json.dump(data, f, indent=2)
    
    def clear_cache(self) -> None:
        """Delete cached tokens."""
        if self.token_cache_path.exists():
            self.token_cache_path.unlink()
        
        self._access_token = None
        self._refresh_token = None
        self._expires_at = None
```

## Step 4: Implement MusicService

`your_service/client.py`:

```python
"""
Your Service client implementing the MusicService interface.
"""

import requests

from ..base import MusicService
from ...core.models import Song, Artist, Album, Playlist, LikeStatus

from .auth import YourServiceAuth
from .constants import API_BASE_URL, PLATFORM_NAME, DEFAULT_LIBRARY_LIMIT
from .exceptions import YourServiceAPIError, YourServiceAuthError


class YourService(MusicService):
    """
    Your Service implementation of the MusicService interface.
    """
    
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        auth: YourServiceAuth | None = None,
    ):
        if auth is not None:
            self._auth = auth
        else:
            self._auth = YourServiceAuth(
                client_id=client_id,
                client_secret=client_secret,
            )
    
    # =========================================================================
    # MusicService Required Properties
    # =========================================================================
    
    @property
    def name(self) -> str:
        return "Your Service"
    
    @property
    def is_authenticated(self) -> bool:
        return self._auth.is_authenticated
    
    # =========================================================================
    # MusicService Required Methods - Auth
    # =========================================================================
    
    def authenticate(self) -> None:
        self._auth.authenticate()
    
    # =========================================================================
    # MusicService Required Methods - Liked Songs
    # =========================================================================
    
    def get_liked_songs(self, limit: int | None = None) -> list[Song]:
        """Fetch user's liked songs."""
        if limit is None:
            limit = DEFAULT_LIBRARY_LIMIT
        
        songs = []
        offset = 0
        
        while len(songs) < limit:
            response = self._api_request(
                "GET",
                "/me/library/tracks",
                params={"limit": 50, "offset": offset}
            )
            
            items = response.get("items", [])
            if not items:
                break
            
            for item in items:
                song = self._parse_track(item)
                songs.append(song)
                
                if len(songs) >= limit:
                    break
            
            offset += len(items)
        
        return songs
    
    def like_song(self, song: Song) -> bool:
        """Add song to user's library."""
        track_id = self._get_track_id(song)
        if not track_id:
            return False
        
        try:
            self._api_request(
                "PUT",
                f"/me/library/tracks/{track_id}"
            )
            return True
        except YourServiceAPIError:
            return False
    
    def unlike_song(self, song: Song) -> bool:
        """Remove song from user's library."""
        track_id = self._get_track_id(song)
        if not track_id:
            return False
        
        try:
            self._api_request(
                "DELETE",
                f"/me/library/tracks/{track_id}"
            )
            return True
        except YourServiceAPIError:
            return False
    
    def is_song_liked(self, song: Song) -> bool:
        """Check if song is in user's library."""
        track_id = self._get_track_id(song)
        if not track_id:
            return False
        
        response = self._api_request(
            "GET",
            f"/me/library/tracks/{track_id}/check"
        )
        return response.get("is_saved", False)
    
    # =========================================================================
    # MusicService Required Methods - Search
    # =========================================================================
    
    def search_songs(self, query: str, limit: int = 10) -> list[Song]:
        """Search for songs."""
        response = self._api_request(
            "GET",
            "/search",
            params={
                "q": query,
                "type": "track",
                "limit": limit
            }
        )
        
        songs = []
        for item in response.get("tracks", {}).get("items", []):
            songs.append(self._parse_track(item))
        
        return songs
    
    # =========================================================================
    # MusicService Required Methods - Playlists
    # =========================================================================
    
    def get_playlists(self) -> list[Playlist]:
        """Get user's playlists."""
        response = self._api_request("GET", "/me/playlists")
        
        playlists = []
        for item in response.get("items", []):
            playlists.append(self._parse_playlist(item))
        
        return playlists
    
    def get_playlist_songs(
        self,
        playlist: Playlist,
        limit: int | None = None
    ) -> list[Song]:
        """Get songs in a playlist."""
        playlist_id = playlist.get_platform_id(PLATFORM_NAME)
        if not playlist_id:
            return []
        
        response = self._api_request(
            "GET",
            f"/playlists/{playlist_id}/tracks",
            params={"limit": limit or 100}
        )
        
        songs = []
        for item in response.get("items", []):
            songs.append(self._parse_track(item.get("track", {})))
        
        return songs
    
    def create_playlist(
        self,
        name: str,
        description: str = ""
    ) -> Playlist:
        """Create a new playlist."""
        response = self._api_request(
            "POST",
            "/me/playlists",
            json={"name": name, "description": description}
        )
        
        return self._parse_playlist(response)
    
    def add_songs_to_playlist(
        self,
        playlist: Playlist,
        songs: list[Song]
    ) -> bool:
        """Add songs to a playlist."""
        playlist_id = playlist.get_platform_id(PLATFORM_NAME)
        if not playlist_id:
            return False
        
        track_ids = []
        for song in songs:
            track_id = self._get_track_id(song)
            if track_id:
                track_ids.append(track_id)
        
        if not track_ids:
            return False
        
        try:
            self._api_request(
                "POST",
                f"/playlists/{playlist_id}/tracks",
                json={"track_ids": track_ids}
            )
            return True
        except YourServiceAPIError:
            return False
    
    # =========================================================================
    # MusicService Optional Methods
    # =========================================================================
    
    def get_song_by_isrc(self, isrc: str) -> Song | None:
        """Get song by ISRC (if supported by API)."""
        try:
            response = self._api_request(
                "GET",
                "/search",
                params={"isrc": isrc, "type": "track", "limit": 1}
            )
            
            items = response.get("tracks", {}).get("items", [])
            if items:
                return self._parse_track(items[0])
        except YourServiceAPIError:
            pass
        
        return None
    
    # =========================================================================
    # Internal - API Requests
    # =========================================================================
    
    def _api_request(
        self,
        method: str,
        endpoint: str,
        params: dict | None = None,
        json: dict | None = None,
    ) -> dict:
        """Make authenticated API request."""
        url = f"{API_BASE_URL}{endpoint}"
        
        headers = {
            "Authorization": f"Bearer {self._auth.access_token}",
            "Content-Type": "application/json",
        }
        
        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=json,
        )
        
        if response.status_code == 401:
            raise YourServiceAuthError("Authentication expired")
        
        if response.status_code >= 400:
            raise YourServiceAPIError(
                f"API error: {response.text}",
                status_code=response.status_code
            )
        
        if response.content:
            return response.json()
        return {}
    
    # =========================================================================
    # Internal - Data Parsing
    # =========================================================================
    
    def _parse_track(self, data: dict) -> Song:
        """Convert API track data to Song model."""
        # Parse artists
        artists = []
        for artist_data in data.get("artists", []):
            artists.append(Artist(
                name=artist_data.get("name", "Unknown"),
                platform_ids={PLATFORM_NAME: artist_data.get("id")}
            ))
        
        # Parse album
        album = None
        album_data = data.get("album")
        if album_data:
            album = Album(
                name=album_data.get("name", "Unknown"),
                platform_ids={PLATFORM_NAME: album_data.get("id")}
            )
        
        return Song(
            title=data.get("name", data.get("title", "Unknown")),
            artists=artists,
            album=album,
            duration_ms=data.get("duration_ms"),
            isrc=data.get("isrc") or data.get("external_ids", {}).get("isrc"),
            platform_ids={PLATFORM_NAME: data.get("id")},
            like_status=LikeStatus.NEUTRAL,
            thumbnail_url=self._get_thumbnail(data),
        )
    
    def _parse_playlist(self, data: dict) -> Playlist:
        """Convert API playlist data to Playlist model."""
        return Playlist(
            name=data.get("name", "Unknown"),
            description=data.get("description"),
            song_count=data.get("track_count"),
            platform_ids={PLATFORM_NAME: data.get("id")},
            thumbnail_url=self._get_thumbnail(data),
        )
    
    def _get_thumbnail(self, data: dict) -> str | None:
        """Extract thumbnail URL from API response."""
        images = data.get("images", [])
        if images:
            # Prefer medium-sized image
            for img in images:
                if img.get("height", 0) in range(200, 400):
                    return img.get("url")
            return images[0].get("url")
        return None
    
    def _get_track_id(self, song: Song) -> str | None:
        """Get platform-specific track ID from song."""
        # First check if we already have the ID
        track_id = song.get_platform_id(PLATFORM_NAME)
        if track_id:
            return track_id
        
        # Try to find by ISRC
        if song.isrc:
            found = self.get_song_by_isrc(song.isrc)
            if found:
                return found.get_platform_id(PLATFORM_NAME)
        
        # Fall back to search
        results = self.search_songs(
            f"{song.title} {song.artist_names}",
            limit=1
        )
        if results:
            return results[0].get_platform_id(PLATFORM_NAME)
        
        return None
```

## Step 5: Create Exports

`your_service/__init__.py`:

```python
"""
Your Service integration for Music Sync.
"""

from .client import YourService
from .auth import YourServiceAuth
from .exceptions import (
    YourServiceError,
    YourServiceAuthError,
    YourServiceAPIError,
)

__all__ = [
    "YourService",
    "YourServiceAuth",
    "YourServiceError",
    "YourServiceAuthError",
    "YourServiceAPIError",
]
```

## Step 6: Add CLI Commands

Update `cli.py` to add commands for your service:

```python
# Add to imports
from music_sync.services.your_service import YourService

# Add helper function
def get_your_service_client() -> YourService:
    client_id = os.environ.get("YOUR_SERVICE_CLIENT_ID")
    client_secret = os.environ.get("YOUR_SERVICE_CLIENT_SECRET")
    if not client_id or not client_secret:
        print("Error: YOUR_SERVICE_CLIENT_ID and YOUR_SERVICE_CLIENT_SECRET not set")
        sys.exit(1)
    return YourService(client_id=client_id, client_secret=client_secret)

# Add command functions
def your_service_auth(args):
    client = get_your_service_client()
    client.authenticate()
    print("✓ Authenticated!")

def your_service_liked(args):
    client = get_your_service_client()
    songs = client.get_liked_songs(limit=args.limit)
    print_songs(songs, "Your Service Liked Songs")

# ... etc

# Add to argument parser
your_service_parser = subparsers.add_parser("your-service", help="Your Service commands")
your_service_subparsers = your_service_parser.add_subparsers(dest="command")

your_service_auth_parser = your_service_subparsers.add_parser("auth", help="Authenticate")
your_service_auth_parser.set_defaults(func=your_service_auth)

# ... etc

# Update get_service() function
def get_service(name: str):
    if name == "spotify":
        return get_spotify_client()
    elif name == "youtube":
        return get_youtube_client()
    elif name == "your-service":
        return get_your_service_client()
    # ...
```

## Step 7: Update Environment

Add to `.env.example`:

```bash
# Your Service
YOUR_SERVICE_CLIENT_ID=your_client_id
YOUR_SERVICE_CLIENT_SECRET=your_client_secret
```

## Testing Your Service

Create tests in `tests/services/test_your_service.py`:

```python
import pytest
from unittest.mock import Mock, patch

from music_sync.services.your_service import YourService
from music_sync.core.models import Song, Artist


class TestYourService:
    
    @pytest.fixture
    def mock_auth(self):
        auth = Mock()
        auth.is_authenticated = True
        auth.access_token = "test_token"
        return auth
    
    @pytest.fixture
    def service(self, mock_auth):
        return YourService(
            client_id="test_id",
            client_secret="test_secret",
            auth=mock_auth
        )
    
    def test_name(self, service):
        assert service.name == "Your Service"
    
    @patch("requests.request")
    def test_search_songs(self, mock_request, service):
        mock_request.return_value.status_code = 200
        mock_request.return_value.json.return_value = {
            "tracks": {
                "items": [{
                    "id": "123",
                    "name": "Test Song",
                    "artists": [{"id": "456", "name": "Test Artist"}],
                }]
            }
        }
        
        results = service.search_songs("test query")
        
        assert len(results) == 1
        assert results[0].title == "Test Song"
        assert results[0].artists[0].name == "Test Artist"
    
    # ... more tests
```

## Checklist

Before submitting your service implementation:

- [ ] Implements all `MusicService` abstract methods
- [ ] Handles authentication and token refresh
- [ ] Maps API responses to common models correctly
- [ ] Includes ISRC in Song model (if available from API)
- [ ] Handles rate limiting appropriately
- [ ] Has proper error handling with custom exceptions
- [ ] Exports are defined in `__init__.py`
- [ ] CLI commands are added
- [ ] Environment variables documented
- [ ] Tests pass
- [ ] Documentation updated

## API Documentation References

When implementing a new service, refer to these official API docs:

| Service | API Documentation |
|---------|-------------------|
| Apple Music | https://developer.apple.com/documentation/applemusicapi |
| Tidal | https://developer.tidal.com/documentation |
| Deezer | https://developers.deezer.com/api |
| Amazon Music | https://developer.amazon.com/docs/amazon-music |
| SoundCloud | https://developers.soundcloud.com/docs/api |
| Last.fm | https://www.last.fm/api |