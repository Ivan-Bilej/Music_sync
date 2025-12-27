"""
Abstract base class defining the interface all music services must implement.

This ensures any new service (Spotify, YouTube Music, Apple Music, Tidal, etc.)
can be plugged into the sync engine without modifying existing code.
"""

from abc import ABC, abstractmethod

from ..core.models import Song, Playlist


class MusicService(ABC):
    """
    Abstract base class for music streaming services.

    All music services must implement the required abstract methods.
    Optional methods have default implementations that raise NotImplementedError.

    Example:
        class SpotifyService(MusicService):
            @property
            def name(self) -> str:
                return "Spotify"

            def authenticate(self) -> None:
                # OAuth flow here
                ...
    """

    # =========================================================================
    # Required Properties
    # =========================================================================

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Service name for display purposes.

        Returns:
            Human-readable service name (e.g., "Spotify", "YouTube Music")
        """
        ...

    @property
    @abstractmethod
    def is_authenticated(self) -> bool:
        """
        Check if the service is currently authenticated.

        Returns:
            True if authenticated and ready to make API calls, False otherwise
        """
        ...

    # =========================================================================
    # Required Methods - Authentication
    # =========================================================================

    @abstractmethod
    def authenticate(self) -> None:
        """
        Set up authentication for this service.

        This may involve OAuth flows, loading tokens from files, 
        or prompting for credentials.

        Raises:
            AuthenticationError: If authentication fails
        """
        ...

    # =========================================================================
    # Required Methods - Liked Songs
    # =========================================================================

    @abstractmethod
    def get_liked_songs(self, limit: int | None = None) -> list[Song]:
        """
        Fetch liked/saved songs from the user's library.

        Args:
            limit: Maximum number of songs to fetch. None means fetch all.

        Returns:
            List of Song objects from the user's liked/saved songs
        """
        ...

    @abstractmethod
    def like_song(self, song: Song) -> bool:
        """
        Add a song to the user's liked/saved songs.

        Args:
            song: The song to like. Must have a platform_id for this service,
                  or enough metadata to search for it.

        Returns:
            True if the song was successfully liked, False otherwise
        """
        ...

    @abstractmethod
    def unlike_song(self, song: Song) -> bool:
        """
        Remove a song from the user's liked/saved songs.

        Args:
            song: The song to unlike

        Returns:
            True if the song was successfully unliked, False otherwise
        """
        ...

    @abstractmethod
    def is_song_liked(self, song: Song) -> bool:
        """
        Check if a song is already in the user's liked/saved songs.

        Args:
            song: The song to check

        Returns:
            True if the song is already liked, False otherwise
        """
        ...

    # =========================================================================
    # Required Methods - Search
    # =========================================================================

    @abstractmethod
    def search_songs(self, query: str, limit: int = 10) -> list[Song]:
        """
        Search for songs on this service.

        Args:
            query: Search query string (e.g., "Bohemian Rhapsody Queen")
            limit: Maximum number of results to return

        Returns:
            List of Song objects matching the query
        """
        ...

    def search_song(self, title: str, artist: str) -> Song | None:
        """
        Search for a specific song by title and artist.

        This is a convenience method that builds a query from title + artist
        and returns the first result.

        Args:
            title: Song title
            artist: Artist name

        Returns:
            The best matching Song, or None if not found
        """
        query = f"{title} {artist}"
        results = self.search_songs(query, limit=1)
        return results[0] if results else None

    # =========================================================================
    # Optional Methods - Playlists
    # =========================================================================

    def get_playlists(self) -> list[Playlist]:
        """
        Fetch the user's playlists.

        Returns:
            List of Playlist objects

        Raises:
            NotImplementedError: If this service doesn't support playlist fetching
        """
        raise NotImplementedError(f"{self.name} does not support playlist fetching")

    def get_playlist_songs(self, playlist: Playlist) -> list[Song]:
        """
        Fetch all songs in a playlist.

        Args:
            playlist: The playlist to fetch songs from

        Returns:
            List of Song objects in the playlist

        Raises:
            NotImplementedError: If this service doesn't support playlist fetching
        """
        raise NotImplementedError(f"{self.name} does not support playlist fetching")

    def create_playlist(self, name: str, description: str = "", public: bool = True) -> Playlist:
        """
        Create a new playlist.

        Args:
            name: Playlist name
            description: Optional playlist description
            public: Whether the playlist should be public

        Returns:
            The created Playlist object

        Raises:
            NotImplementedError: If this service doesn't support playlist creation
        """
        raise NotImplementedError(f"{self.name} does not support playlist creation")

    def add_songs_to_playlist(self, playlist: Playlist, songs: list[Song]) -> int:
        """
        Add songs to an existing playlist.

        Args:
            playlist: The playlist to add songs to
            songs: List of songs to add

        Returns:
            Number of songs successfully added

        Raises:
            NotImplementedError: If this service doesn't support playlist modification
        """
        raise NotImplementedError(f"{self.name} does not support playlist modification")

    # =========================================================================
    # Optional Methods - Additional Features
    # =========================================================================

    def get_song_by_isrc(self, isrc: str) -> Song | None:
        """
        Find a song by its ISRC (International Standard Recording Code).

        ISRC is a universal identifier, so this provides the most reliable matching.
        Not all services support ISRC lookup directly.

        Args:
            isrc: The ISRC code (e.g., "USUM71703861")

        Returns:
            The matching Song, or None if not found

        Raises:
            NotImplementedError: If this service doesn't support ISRC lookup
        """
        raise NotImplementedError(f"{self.name} does not support ISRC lookup")

    def get_song_details(self, song: Song) -> Song:
        """
        Fetch full details for a song (useful when you only have partial info).

        Args:
            song: A Song with at least a platform_id for this service

        Returns:
            Song with all available metadata populated

        Raises:
            NotImplementedError: If this service doesn't support fetching song details
        """
        raise NotImplementedError(f"{self.name} does not support fetching song details")

    # =========================================================================
    # Utility Methods
    # =========================================================================

    def __repr__(self) -> str:
        auth_status = "authenticated" if self.is_authenticated else "not authenticated"
        return f"<{self.__class__.__name__}({self.name}, {auth_status})>"