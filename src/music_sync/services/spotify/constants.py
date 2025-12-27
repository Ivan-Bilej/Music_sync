"""
Constants for Spotify API integration.
"""

# OAuth endpoints
SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"

# OAuth redirect URI
# Note: Spotify no longer allows "localhost" - must use IP address
# Make sure to add this exact URI in your Spotify Developer Dashboard
DEFAULT_REDIRECT_URI = "http://127.0.0.1:8888/callback"

# API base URL
SPOTIFY_API_BASE_URL = "https://api.spotify.com/v1"

# API limits
API_PAGE_SIZE = 50      # Max items per page for most endpoints
API_BATCH_SIZE = 50     # Max items for batch operations (like/unlike)

# Default OAuth scopes for music sync functionality
DEFAULT_SCOPES = [
    "user-library-read",       # Read saved tracks
    "user-library-modify",     # Add/remove saved tracks
    "playlist-read-private",   # Read private playlists
    "playlist-read-collaborative",  # Read collaborative playlists
    "playlist-modify-public",  # Create/modify public playlists
    "playlist-modify-private", # Create/modify private playlists
]