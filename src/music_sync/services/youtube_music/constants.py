"""
Constants for YouTube Music API integration.
"""

# =============================================================================
# Platform Identifier
# =============================================================================

# Platform identifier used in platform_ids dict
PLATFORM_NAME = "youtube_music"

# =============================================================================
# API Limits
# =============================================================================

# Default limit for fetching library songs
DEFAULT_LIBRARY_LIMIT = 1000

# Search result limits
DEFAULT_SEARCH_LIMIT = 20
MAX_SEARCH_LIMIT = 50

# Playlist limits
MAX_PLAYLIST_ITEMS = 5000

# =============================================================================
# Special Playlist IDs
# =============================================================================

# Liked songs playlist ID (special playlist in YouTube Music)
LIKED_SONGS_PLAYLIST_ID = "LM"

# History playlist ID
HISTORY_PLAYLIST_ID = "HL"

# =============================================================================
# Rating Values (for rate_song)
# =============================================================================

RATING_LIKE = "LIKE"
RATING_DISLIKE = "DISLIKE"
RATING_INDIFFERENT = "INDIFFERENT"  # Removes rating

# =============================================================================
# Search Filters
# =============================================================================

FILTER_SONGS = "songs"
FILTER_VIDEOS = "videos"
FILTER_ALBUMS = "albums"
FILTER_ARTISTS = "artists"
FILTER_PLAYLISTS = "playlists"

# =============================================================================
# Privacy Status (for playlists)
# =============================================================================

PRIVACY_PUBLIC = "PUBLIC"
PRIVACY_PRIVATE = "PRIVATE"
PRIVACY_UNLISTED = "UNLISTED"

# =============================================================================
# Video Types
# =============================================================================

# Original Music Video - uploaded by artist with actual video content
VIDEO_TYPE_OMV = "MUSIC_VIDEO_TYPE_OMV"

# User Generated Content - uploaded by regular YouTube user
VIDEO_TYPE_UGC = "MUSIC_VIDEO_TYPE_UGC"

# Audio Track Video - high quality song with cover image (not a real video)
VIDEO_TYPE_ATV = "MUSIC_VIDEO_TYPE_ATV"

# Official source music - official video but not for a single track
VIDEO_TYPE_OFFICIAL = "MUSIC_VIDEO_TYPE_OFFICIAL_SOURCE_MUSIC"

# =============================================================================
# Order Options (for library queries)
# =============================================================================

ORDER_A_TO_Z = "a_to_z"
ORDER_Z_TO_A = "z_to_a"
ORDER_RECENTLY_ADDED = "recently_added"