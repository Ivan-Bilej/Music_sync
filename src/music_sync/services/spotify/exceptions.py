class SpotifyError(Exception):
    """Base exception for Spotify-related errors."""
    pass


class SpotifyAuthError(SpotifyError):
    """Raised when Spotify authentication fails."""
    pass


class SpotifyAPIError(SpotifyError):
    """Raised when a Spotify API request fails."""
    pass