class YouTubeMusicError(Exception):
    """Base exception for YouTube Music-related errors."""
    pass


class YouTubeMusicAuthError(YouTubeMusicError):
    """Raised when YouTube Music authentication fails."""
    pass


class YouTubeMusicAPIError(YouTubeMusicError):
    """Raised when a YouTube Music API request fails."""
    pass