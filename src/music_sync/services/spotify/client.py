"""
Spotify service client implementing the MusicService interface.

This module provides full access to Spotify's library and search functionality,
converting between Spotify's API format and our platform-agnostic models.

Usage:
    from music_sync.services.spotify import SpotifyService

    spotify = SpotifyService(client_id="your_client_id")
    spotify.authenticate()

    liked_songs = spotify.get_liked_songs()
    results = spotify.search_songs("Bohemian Rhapsody Queen")
"""

import time
from datetime import date
import requests
from ..base import MusicService
from ...core.models import Song, Artist, Album, Playlist, LikeStatus
from .auth import SpotifyAuth
from .constants import SPOTIFY_API_BASE_URL, API_BATCH_SIZE, API_PAGE_SIZE
from .exceptions import SpotifyAPIError, SpotifyAuthError


class SpotifyService(MusicService):
    """
    Spotify implementation of the MusicService interface.

    Provides access to user's library (liked songs, playlists) and search
    functionality. Handles authentication via OAuth 2.0 with PKCE.

    Args:
        client_id: Spotify application client ID
        auth: Pre-configured SpotifyAuth instance (optional)

    Example:
        spotify = SpotifyService(client_id="abc123")
        spotify.authenticate()

        # Get all liked songs
        songs = spotify.get_liked_songs()

        # Search for a song
        results = spotify.search_songs("Never Gonna Give You Up")
    """

    PLATFORM_NAME = "spotify"

    def __init__(self, client_id: str | None = None, auth: SpotifyAuth | None = None):
        if auth is not None:
            self._auth = auth
        elif client_id is not None:
            self._auth = SpotifyAuth(client_id=client_id)
        else:
            raise ValueError("Must provide either client_id or auth")

        self._session = requests.Session()

    # =========================================================================
    # MusicService Required Properties
    # =========================================================================

    @property
    def name(self) -> str:
        """Service name for display."""
        return "Spotify"

    @property
    def is_authenticated(self) -> bool:
        """Check if service is currently authenticated."""
        return self._auth.is_authenticated

    # =========================================================================
    # MusicService Required Methods - Authentication
    # =========================================================================

    def authenticate(self) -> None:
        """
        Run OAuth authentication flow.

        Opens browser for user to authorize, then stores tokens for future use.
        """
        self._auth.authenticate()

    # =========================================================================
    # MusicService Required Methods - Liked Songs
    # =========================================================================

    def get_liked_songs(self, limit: int | None = None) -> list[Song]:
        """
        Fetch liked/saved songs from user's library.

        Args:
            limit: Maximum number of songs to fetch. None fetches all.

        Returns:
            List of Song objects from user's saved tracks
        """
        songs = []
        offset = 0
        page_size = min(API_PAGE_SIZE, limit) if limit else API_PAGE_SIZE

        while True:
            # Check if we've reached the requested limit
            if limit and len(songs) >= limit:
                break

            # Adjust page size for final request
            if limit:
                page_size = min(API_PAGE_SIZE, limit - len(songs))

            response = self._api_request(
                "GET",
                "/me/tracks",
                params={"limit": page_size, "offset": offset}
            )

            items = response.get("items", [])
            if not items:
                break

            for item in items:
                track_data = item.get("track")
                if track_data:
                    song = self._parse_track(track_data)
                    song.like_status = LikeStatus.LIKED
                    songs.append(song)

            # Check if there are more pages
            if response.get("next") is None:
                break

            offset += page_size

        return songs

    def like_song(self, song: Song) -> bool:
        """
        Add a song to user's saved tracks.

        Args:
            song: Song to save. Must have Spotify ID in platform_ids,
                  or will attempt to find it via search.

        Returns:
            True if successfully saved, False otherwise
        """
        track_id = self._get_or_find_track_id(song)
        if not track_id:
            return False

        try:
            self._api_request(
                "PUT",
                "/me/tracks",
                json={"ids": [track_id]}
            )
            return True
        except SpotifyAPIError:
            return False

    def unlike_song(self, song: Song) -> bool:
        """
        Remove a song from user's saved tracks.

        Args:
            song: Song to remove

        Returns:
            True if successfully removed, False otherwise
        """
        track_id = self._get_or_find_track_id(song)
        if not track_id:
            return False

        try:
            self._api_request(
                "DELETE",
                "/me/tracks",
                json={"ids": [track_id]}
            )
            return True
        except SpotifyAPIError:
            return False

    def is_song_liked(self, song: Song) -> bool:
        """
        Check if a song is in user's saved tracks.

        Args:
            song: Song to check

        Returns:
            True if song is saved, False otherwise
        """
        track_id = self._get_or_find_track_id(song)
        if not track_id:
            return False

        response = self._api_request(
            "GET",
            "/me/tracks/contains",
            params={"ids": track_id}
        )

        return response[0] if response else False

    def check_songs_liked(self, songs: list[Song]) -> dict[str, bool]:
        """
        Check if multiple songs are in user's saved tracks (batch operation).

        Args:
            songs: List of songs to check

        Returns:
            Dict mapping song title to liked status
        """
        results = {}

        # Get track IDs for all songs
        track_ids = []
        id_to_song = {}

        for song in songs:
            track_id = self._get_or_find_track_id(song)
            if track_id:
                track_ids.append(track_id)
                id_to_song[track_id] = song

        # Check in batches of 50 (API limit)
        for i in range(0, len(track_ids), API_BATCH_SIZE):
            batch = track_ids[i:i + API_BATCH_SIZE]
            response = self._api_request(
                "GET",
                "/me/tracks/contains",
                params={"ids": ",".join(batch)}
            )

            for track_id, is_liked in zip(batch, response):
                song = id_to_song[track_id]
                results[song.title] = is_liked

        return results

    # =========================================================================
    # MusicService Required Methods - Search
    # =========================================================================

    def search_songs(self, query: str, limit: int = 10) -> list[Song]:
        """
        Search for songs on Spotify.

        Args:
            query: Search query (e.g., "Bohemian Rhapsody Queen")
            limit: Maximum number of results

        Returns:
            List of matching Song objects
        """
        response = self._api_request(
            "GET",
            "/search",
            params={
                "q": query,
                "type": "track",
                "limit": min(limit, API_PAGE_SIZE)
            }
        )

        songs = []
        tracks = response.get("tracks", {}).get("items", [])

        for track_data in tracks:
            songs.append(self._parse_track(track_data))

        return songs

    # =========================================================================
    # MusicService Optional Methods - ISRC Lookup
    # =========================================================================

    def get_song_by_isrc(self, isrc: str) -> Song | None:
        """
        Find a song by its ISRC (International Standard Recording Code).

        ISRC provides the most reliable cross-platform matching.

        Args:
            isrc: ISRC code (e.g., "USUM71703861")

        Returns:
            Matching Song or None if not found
        """
        # Spotify supports ISRC search with isrc: prefix
        response = self._api_request(
            "GET",
            "/search",
            params={
                "q": f"isrc:{isrc}",
                "type": "track",
                "limit": 1
            }
        )

        tracks = response.get("tracks", {}).get("items", [])
        if tracks:
            return self._parse_track(tracks[0])

        return None

    # =========================================================================
    # MusicService Optional Methods - Song Details
    # =========================================================================

    def get_song_details(self, song: Song) -> Song:
        """
        Fetch full details for a song.

        Args:
            song: Song with Spotify ID in platform_ids

        Returns:
            Song with all available metadata
        """
        track_id = song.get_platform_id(self.PLATFORM_NAME)
        if not track_id:
            raise SpotifyAPIError("Song has no Spotify ID")

        track_data = self._api_request("GET", f"/tracks/{track_id}")
        return self._parse_track(track_data)

    # =========================================================================
    # MusicService Optional Methods - Playlists
    # =========================================================================

    def get_playlists(self) -> list[Playlist]:
        """Fetch user's playlists."""
        playlists = []
        offset = 0

        while True:
            response = self._api_request(
                "GET",
                "/me/playlists",
                params={"limit": API_PAGE_SIZE, "offset": offset}
            )

            items = response.get("items", [])
            if not items:
                break

            for item in items:
                playlists.append(self._parse_playlist(item))

            if response.get("next") is None:
                break

            offset += API_PAGE_SIZE

        return playlists

    def get_playlist_songs(self, playlist: Playlist) -> list[Song]:
        """Fetch all songs in a playlist."""
        playlist_id = playlist.get_platform_id(self.PLATFORM_NAME)
        if not playlist_id:
            raise SpotifyAPIError("Playlist has no Spotify ID")

        songs = []
        offset = 0

        while True:
            response = self._api_request(
                "GET",
                f"/playlists/{playlist_id}/tracks",
                params={"limit": API_PAGE_SIZE, "offset": offset}
            )

            items = response.get("items", [])
            if not items:
                break

            for item in items:
                track_data = item.get("track")
                if track_data and track_data.get("type") == "track":
                    songs.append(self._parse_track(track_data))

            if response.get("next") is None:
                break

            offset += API_PAGE_SIZE

        return songs

    def create_playlist(self, name: str, description: str = "", public: bool = True) -> Playlist:
        """Create a new playlist."""
        # First get user ID
        user_response = self._api_request("GET", "/me")
        user_id = user_response["id"]

        response = self._api_request(
            "POST",
            f"/users/{user_id}/playlists",
            json={
                "name": name,
                "description": description,
                "public": public
            }
        )

        return self._parse_playlist(response)

    def add_songs_to_playlist(self, playlist: Playlist, songs: list[Song]) -> int:
        """Add songs to a playlist."""
        playlist_id = playlist.get_platform_id(self.PLATFORM_NAME)
        if not playlist_id:
            raise SpotifyAPIError("Playlist has no Spotify ID")

        # Collect URIs for all songs
        uris = []
        for song in songs:
            track_id = self._get_or_find_track_id(song)
            if track_id:
                uris.append(f"spotify:track:{track_id}")

        if not uris:
            return 0

        # Add in batches of 100 (API limit for playlist additions)
        added = 0
        for i in range(0, len(uris), 100):
            batch = uris[i:i + 100]
            self._api_request(
                "POST",
                f"/playlists/{playlist_id}/tracks",
                json={"uris": batch}
            )
            added += len(batch)

        return added

    # =========================================================================
    # API Request Handling
    # =========================================================================

    def _api_request(
            self,
            method: str,
            endpoint: str,
            params: dict | None = None,
            json: dict | None = None,
    ) -> dict | list:
        """
        Make an authenticated request to the Spotify API.

        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint (e.g., "/me/tracks")
            params: Query parameters
            json: JSON body data

        Returns:
            Parsed JSON response

        Raises:
            SpotifyAuthError: If not authenticated
            SpotifyAPIError: If API request fails
        """
        if not self.is_authenticated:
            raise SpotifyAuthError("Not authenticated - call authenticate() first")

        url = f"{SPOTIFY_API_BASE_URL}{endpoint}"
        headers = self._auth.get_auth_header()

        response = self._session.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=json,
        )

        # Handle rate limiting
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 1))
            time.sleep(retry_after)
            return self._api_request(method, endpoint, params, json)

        # Handle auth errors (token might have expired mid-session)
        if response.status_code == 401:
            self._auth.refresh_access_token()
            headers = self._auth.get_auth_header()
            response = self._session.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=json,
            )

        # Handle errors
        if response.status_code >= 400:
            error_data = response.json() if response.text else {}
            error_msg = error_data.get("error", {}).get("message", f"HTTP {response.status_code}")
            raise SpotifyAPIError(f"API request failed: {error_msg}")

        # Some endpoints return empty body on success (PUT/DELETE)
        if response.status_code == 204 or not response.text:
            return {}

        return response.json()

    # =========================================================================
    # Data Parsing
    # =========================================================================

    def _parse_track(self, track_data: dict) -> Song:
        """
        Convert Spotify track JSON to Song model.

        Args:
            track_data: Track object from Spotify API

        Returns:
            Song with all available metadata
        """
        # Parse artists
        artists = [
            Artist(
                name=artist["name"],
                platform_ids={self.PLATFORM_NAME: artist["id"]}
            )
            for artist in track_data.get("artists", [])
        ]

        # Parse album
        album_data = track_data.get("album")
        album = None
        thumbnail_url = None

        if album_data:
            album_artists = [
                Artist(
                    name=artist["name"],
                    platform_ids={self.PLATFORM_NAME: artist["id"]}
                )
                for artist in album_data.get("artists", [])
            ]

            # Parse release date
            release_date = None
            release_date_str = album_data.get("release_date")
            if release_date_str:
                try:
                    precision = album_data.get("release_date_precision", "day")
                    if precision == "year":
                        release_date = date(int(release_date_str), 1, 1)
                    elif precision == "month":
                        year, month = release_date_str.split("-")
                        release_date = date(int(year), int(month), 1)
                    else:
                        year, month, day = release_date_str.split("-")
                        release_date = date(int(year), int(month), int(day))
                except (ValueError, AttributeError):
                    pass

            # Get thumbnail (prefer medium size ~300px)
            images = album_data.get("images", [])
            if images:
                # Spotify returns images largest first, get middle or first
                thumbnail_url = images[len(images) // 2]["url"] if len(images) > 1 else images[0]["url"]

            album = Album(
                name=album_data.get("name", ""),
                artists=album_artists,
                release_date=release_date,
                track_count=album_data.get("total_tracks"),
                platform_ids={self.PLATFORM_NAME: album_data["id"]},
                thumbnail_url=thumbnail_url,
            )

        # Extract ISRC from external_ids
        isrc = track_data.get("external_ids", {}).get("isrc")

        return Song(
            title=track_data.get("name", ""),
            artists=artists,
            album=album,
            duration_ms=track_data.get("duration_ms"),
            isrc=isrc,
            explicit=track_data.get("explicit", False),
            platform_ids={self.PLATFORM_NAME: track_data["id"]},
            thumbnail_url=thumbnail_url,
        )

    def _parse_playlist(self, playlist_data: dict) -> Playlist:
        """
        Convert Spotify playlist JSON to Playlist model.

        Args:
            playlist_data: Playlist object from Spotify API

        Returns:
            Playlist with metadata (songs not loaded)
        """
        # Get thumbnail
        images = playlist_data.get("images", [])
        thumbnail_url = images[0]["url"] if images else None

        return Playlist(
            name=playlist_data.get("name", ""),
            description=playlist_data.get("description", ""),
            owner=playlist_data.get("owner", {}).get("display_name"),
            is_public=playlist_data.get("public", True),
            platform_ids={self.PLATFORM_NAME: playlist_data["id"]},
            thumbnail_url=thumbnail_url,
            song_count=playlist_data.get("tracks", {}).get("total"),
        )

    # =========================================================================
    # Helper Methods
    # =========================================================================

    def _get_or_find_track_id(self, song: Song) -> str | None:
        """
        Get Spotify track ID, searching if necessary.

        Args:
            song: Song to get ID for

        Returns:
            Spotify track ID or None if not found
        """
        # First check if we already have the ID
        track_id = song.get_platform_id(self.PLATFORM_NAME)
        if track_id:
            return track_id

        # Try ISRC search (most reliable)
        if song.isrc:
            found = self.get_song_by_isrc(song.isrc)
            if found:
                return found.get_platform_id(self.PLATFORM_NAME)

        # Fall back to title + artist search
        if song.artists:
            query = f"{song.title} {song.artists[0].name}"
            results = self.search_songs(query, limit=1)
            if results:
                return results[0].get_platform_id(self.PLATFORM_NAME)

        return None