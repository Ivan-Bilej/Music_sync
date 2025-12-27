"""
YouTube Music service client implementing the MusicService interface.

This module wraps ytmusicapi, converting between YouTube Music's API format
and our platform-agnostic models.

Usage:
    from music_sync.services.youtube_music import YouTubeMusicService

    ytm = YouTubeMusicService(
        client_id="your_client_id",
        client_secret="your_client_secret"
    )
    ytm.authenticate()

    liked_songs = ytm.get_liked_songs()
    results = ytm.search_songs("Bohemian Rhapsody Queen")
"""

from ytmusicapi import YTMusic
from ..base import MusicService
from ...core.models import Song, Artist, Album, Playlist, LikeStatus
from .auth import YouTubeMusicAuth
from .constants import (
    PLATFORM_NAME,
    DEFAULT_LIBRARY_LIMIT,
    DEFAULT_SEARCH_LIMIT,
)
from .exceptions import YouTubeMusicAPIError, YouTubeMusicAuthError


class YouTubeMusicService(MusicService):
    """
    YouTube Music implementation of the MusicService interface.

    Wraps ytmusicapi to provide access to user's library (liked songs, playlists)
    and search functionality.

    Args:
        client_id: Google Cloud OAuth client ID
        client_secret: Google Cloud OAuth client secret
        auth: Pre-configured YouTubeMusicAuth instance (optional)

    Example:
        ytm = YouTubeMusicService(
            client_id="your_client_id.apps.googleusercontent.com",
            client_secret="your_client_secret"
        )
        ytm.authenticate()

        # Get liked songs
        songs = ytm.get_liked_songs()

        # Search for a song
        results = ytm.search_songs("Never Gonna Give You Up")
    """

    def __init__(
            self,
            client_id: str | None = None,
            client_secret: str | None = None,
            auth: YouTubeMusicAuth | None = None,
    ):
        if auth is not None:
            self._auth = auth
        else:
            # Create auth - will work for browser auth even without client credentials
            self._auth = YouTubeMusicAuth(
                client_id=client_id,
                client_secret=client_secret,
            )

        # Cached ytmusicapi client
        self._client: YTMusic | None = None

    # =========================================================================
    # MusicService Required Properties
    # =========================================================================

    @property
    def name(self) -> str:
        """Service name for display."""
        return "YouTube Music"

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

        Shows user a URL and code to enter at google.com/device.

        Note: OAuth may have issues with some accounts.
        If you get 400 errors, try authenticate_browser() instead.
        """
        self._auth.authenticate()
        # Clear cached client so it gets recreated
        self._client = None

    def authenticate_browser(self) -> None:
        """
        Run browser-based authentication.

        More reliable than OAuth. Extracts auth headers from your browser.
        """
        self._auth.authenticate_browser()
        # Clear cached client so it gets recreated
        self._client = None

    # =========================================================================
    # Internal - Client Access
    # =========================================================================

    def _get_client(self) -> YTMusic:
        """Get authenticated ytmusicapi client."""
        if self._client is None:
            self._client = self._auth.get_client()
        return self._client

    # =========================================================================
    # MusicService Required Methods - Liked Songs
    # =========================================================================

    def get_liked_songs(self, limit: int | None = None) -> list[Song]:
        """
        Fetch liked songs from user's library.

        Args:
            limit: Maximum number of songs to fetch. None uses default (1000).

        Returns:
            List of Song objects from user's liked songs
        """
        if limit is None:
            limit = DEFAULT_LIBRARY_LIMIT

        try:
            client = self._get_client()
            response = client.get_liked_songs(limit=limit)

            songs = []
            tracks = response.get("tracks", [])

            for track_data in tracks:
                song = self._parse_track(track_data)
                song.like_status = LikeStatus.LIKED
                songs.append(song)

            return songs

        except Exception as e:
            raise YouTubeMusicAPIError(f"Failed to get liked songs: {e}") from e

    def like_song(self, song: Song) -> bool:
        """
        Add a song to user's liked songs (thumbs up).

        Args:
            song: Song to like. Must have YouTube Music videoId in platform_ids,
                  or will attempt to find it via search.

        Returns:
            True if successfully liked, False otherwise
        """
        video_id = self._get_or_find_video_id(song)
        if not video_id:
            return False

        try:
            client = self._get_client()
            client.rate_song(videoId=video_id, rating=LikeStatus.LIKED.to_youtube())
            return True
        except Exception as e:
            return False

    def unlike_song(self, song: Song) -> bool:
        """
        Remove a song from user's liked songs.

        Args:
            song: Song to unlike

        Returns:
            True if successfully unliked, False otherwise
        """
        video_id = self._get_or_find_video_id(song)
        if not video_id:
            return False

        try:
            client = self._get_client()
            # NEUTRAL maps to INDIFFERENT, which removes the like/dislike rating
            client.rate_song(videoId=video_id, rating=LikeStatus.NEUTRAL.to_youtube())
            return True
        except Exception as e:
            return False

    def is_song_liked(self, song: Song) -> bool:
        """
        Check if a song is in user's liked songs.

        Note: This is expensive as YouTube Music doesn't have a direct
        "check if liked" endpoint. We search the liked songs list.

        Args:
            song: Song to check

        Returns:
            True if song is liked, False otherwise
        """
        video_id = self._get_or_find_video_id(song)
        if not video_id:
            return False

        try:
            # Get liked songs and check if this video is in there
            # This is not efficient for repeated checks
            client = self._get_client()
            response = client.get_liked_songs(limit=DEFAULT_LIBRARY_LIMIT)
            tracks = response.get("tracks", [])

            for track in tracks:
                if track.get("videoId") == video_id:
                    return True

            return False

        except Exception:
            return False

    # =========================================================================
    # MusicService Required Methods - Search
    # =========================================================================

    def search_songs(self, query: str, limit: int = DEFAULT_SEARCH_LIMIT) -> list[Song]:
        """
        Search for songs on YouTube Music.

        Args:
            query: Search query (e.g., "Bohemian Rhapsody Queen")
            limit: Maximum number of results

        Returns:
            List of matching Song objects
        """
        try:
            client = self._get_client()
            results = client.search(query=query, filter="songs", limit=limit)

            songs = []
            for item in results:
                # Search results have slightly different format
                song = self._parse_search_result(item)
                if song:
                    songs.append(song)

            return songs

        except Exception as e:
            raise YouTubeMusicAPIError(f"Search failed: {e}") from e

    # =========================================================================
    # MusicService Optional Methods - Playlists
    # =========================================================================

    def get_playlists(self) -> list[Playlist]:
        """Fetch user's playlists."""
        try:
            client = self._get_client()
            results = client.get_library_playlists(limit=100)

            playlists = []
            for item in results:
                playlists.append(self._parse_playlist_summary(item))

            return playlists

        except Exception as e:
            raise YouTubeMusicAPIError(f"Failed to get playlists: {e}") from e

    def get_playlist_songs(self, playlist: Playlist) -> list[Song]:
        """Fetch all songs in a playlist."""
        playlist_id = playlist.get_platform_id(PLATFORM_NAME)
        if not playlist_id:
            raise YouTubeMusicAPIError("Playlist has no YouTube Music ID")

        try:
            client = self._get_client()
            response = client.get_playlist(playlistId=playlist_id, limit=1000)

            songs = []
            tracks = response.get("tracks", [])

            for track_data in tracks:
                songs.append(self._parse_track(track_data))

            return songs

        except Exception as e:
            raise YouTubeMusicAPIError(f"Failed to get playlist songs: {e}") from e

    def create_playlist(
            self,
            name: str,
            description: str = "",
            public: bool = True
    ) -> Playlist:
        """Create a new playlist."""
        try:
            client = self._get_client()
            privacy = "PUBLIC" if public else "PRIVATE"
            playlist_id = client.create_playlist(
                title=name,
                description=description,
                privacy_status=privacy,
            )

            return Playlist(
                name=name,
                description=description,
                is_public=public,
                platform_ids={PLATFORM_NAME: playlist_id},
            )

        except Exception as e:
            raise YouTubeMusicAPIError(f"Failed to create playlist: {e}") from e

    def add_songs_to_playlist(self, playlist: Playlist, songs: list[Song]) -> int:
        """Add songs to a playlist."""
        playlist_id = playlist.get_platform_id(PLATFORM_NAME)
        if not playlist_id:
            raise YouTubeMusicAPIError("Playlist has no YouTube Music ID")

        # Collect video IDs
        video_ids = []
        for song in songs:
            video_id = self._get_or_find_video_id(song)
            if video_id:
                video_ids.append(video_id)

        if not video_ids:
            return 0

        try:
            client = self._get_client()
            client.add_playlist_items(
                playlistId=playlist_id,
                videoIds=video_ids,
            )
            return len(video_ids)

        except Exception as e:
            raise YouTubeMusicAPIError(f"Failed to add songs to playlist: {e}") from e

    # =========================================================================
    # Data Parsing
    # =========================================================================

    def _parse_track(self, track_data: dict) -> Song:
        """
        Convert YouTube Music track data to Song model.

        Args:
            track_data: Track object from ytmusicapi

        Returns:
            Song with all available metadata
        """
        # Parse artists
        artists = []
        artists_data = track_data.get("artists") or []

        # Handle case where artists might be a string or None
        if isinstance(artists_data, list):
            for artist in artists_data:
                if isinstance(artist, dict):
                    artists.append(Artist(
                        name=artist.get("name", "Unknown"),
                        platform_ids={PLATFORM_NAME: artist.get("id", "")} if artist.get("id") else {},
                    ))
                elif isinstance(artist, str):
                    artists.append(Artist(name=artist))

        # Parse album
        album = None
        album_data = track_data.get("album")
        if album_data and isinstance(album_data, dict):
            album = Album(
                name=album_data.get("name", ""),
                platform_ids={PLATFORM_NAME: album_data.get("id", "")} if album_data.get("id") else {},
            )

        # Parse duration
        duration_ms = None
        if "duration_seconds" in track_data and track_data["duration_seconds"]:
            duration_ms = track_data["duration_seconds"] * 1000
        elif "duration" in track_data and track_data["duration"]:
            duration_ms = self._parse_duration_string(track_data["duration"])

        # Get thumbnail
        thumbnail_url = None
        thumbnails = track_data.get("thumbnails") or track_data.get("thumbnail")
        if thumbnails and isinstance(thumbnails, list) and len(thumbnails) > 0:
            # Get middle size thumbnail
            idx = len(thumbnails) // 2
            thumbnail_url = thumbnails[idx].get("url")

        # Parse like status using conversion method
        like_status = LikeStatus.from_youtube(track_data.get("likeStatus", ""))

        return Song(
            title=track_data.get("title", ""),
            artists=artists,
            album=album,
            duration_ms=duration_ms,
            explicit=track_data.get("isExplicit", False),
            platform_ids={PLATFORM_NAME: track_data.get("videoId", "")},
            like_status=like_status,
            thumbnail_url=thumbnail_url,
        )

    def _parse_search_result(self, item: dict) -> Song | None:
        """
        Convert YouTube Music search result to Song model.

        Search results have a slightly different structure than library tracks.
        """
        # Skip if not a song/video
        result_type = item.get("resultType", "")
        if result_type not in ("song", "video", ""):
            return None

        # Search results usually have similar structure to tracks
        return self._parse_track(item)

    def _parse_playlist_summary(self, item: dict) -> Playlist:
        """
        Convert YouTube Music playlist summary to Playlist model.

        Note: This doesn't include the full track list.
        """
        # Get thumbnail
        thumbnail_url = None
        thumbnails = item.get("thumbnails", [])
        if thumbnails and len(thumbnails) > 0:
            thumbnail_url = thumbnails[0].get("url")

        return Playlist(
            name=item.get("title", ""),
            description=item.get("description", ""),
            platform_ids={PLATFORM_NAME: item.get("playlistId", "")},
            thumbnail_url=thumbnail_url,
            song_count=item.get("count"),
        )

    def _parse_duration_string(self, duration_str: str) -> int | None:
        """
        Parse duration string like "3:45" or "1:23:45" to milliseconds.

        Args:
            duration_str: Duration in format "MM:SS" or "H:MM:SS"

        Returns:
            Duration in milliseconds, or None if parsing fails
        """
        if not duration_str:
            return None

        try:
            parts = duration_str.split(":")
            if len(parts) == 2:
                minutes, seconds = int(parts[0]), int(parts[1])
                return (minutes * 60 + seconds) * 1000
            elif len(parts) == 3:
                hours, minutes, seconds = int(parts[0]), int(parts[1]), int(parts[2])
                return (hours * 3600 + minutes * 60 + seconds) * 1000
        except (ValueError, IndexError):
            pass

        return None

    # =========================================================================
    # Helper Methods
    # =========================================================================

    def _get_or_find_video_id(self, song: Song) -> str | None:
        """
        Get YouTube Music video ID, searching if necessary.

        Args:
            song: Song to get ID for

        Returns:
            Video ID or None if not found
        """
        # First check if we already have the ID
        video_id = song.get_platform_id(PLATFORM_NAME)
        if video_id:
            return video_id

        # Fall back to title + artist search
        if song.artists:
            query = f"{song.title} {song.artists[0].name}"
        else:
            query = song.title

        results = self.search_songs(query, limit=1)
        if results:
            return results[0].get_platform_id(PLATFORM_NAME)

        return None