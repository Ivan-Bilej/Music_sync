"""
Platform-agnostic models for music synchronization.

These models represent songs, artists, albums, and playlists in a normalized
format that can be converted to/from any music service's native format.
"""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import TypeAlias

# Type alias for platform-specific IDs
# Maps service name -> ID on that service (e.g., {"spotify": "4iV5W9...", "youtube_music": "dQw4w9..."})
PlatformIds: TypeAlias = dict[str, str]


class LikeStatus(Enum):
    """Unified like status across platforms."""
    LIKED = "liked"
    DISLIKED = "disliked"
    NEUTRAL = "neutral"

    @classmethod
    def from_youtube(cls, status: str) -> "LikeStatus":
        """Convert YouTube Music likeStatus string."""
        mapping = {
            "LIKE": cls.LIKED,
            "DISLIKE": cls.DISLIKED,
            "INDIFFERENT": cls.NEUTRAL,
        }
        return mapping.get(status, cls.NEUTRAL)

    def to_youtube(self) -> str:
        """Convert to YouTube Music rating string."""
        mapping = {
            self.LIKED: "LIKE",
            self.DISLIKED: "DISLIKE",
            self.NEUTRAL: "INDIFFERENT",
        }
        return mapping[self]


@dataclass
class Artist:
    """
    Platform-agnostic artist representation.

    Attributes:
        name: Artist display name
        platform_ids: Service-specific identifiers for this artist
    """
    name: str
    platform_ids: PlatformIds = field(default_factory=dict)

    def get_platform_id(self, platform: str) -> str | None:
        """Get the ID for a specific platform."""
        return self.platform_ids.get(platform)

    def has_platform(self, platform: str) -> bool:
        """Check if this has an ID for the given platform."""
        return platform in self.platform_ids

    def __hash__(self) -> int:
        return hash(self.name.lower())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Artist):
            return False
        return self.name.lower() == other.name.lower()


@dataclass
class Album:
    """
    Platform-agnostic album representation.

    Attributes:
        name: Album title
        artists: List of album artists
        release_date: Album release date (may be partial - year only)
        track_count: Total number of tracks on the album
        platform_ids: Service-specific identifiers
        thumbnail_url: URL to album artwork
    """
    name: str
    artists: list[Artist] = field(default_factory=list)
    release_date: date | None = None
    track_count: int | None = None
    platform_ids: PlatformIds = field(default_factory=dict)
    thumbnail_url: str | None = None

    def get_platform_id(self, platform: str) -> str | None:
        """Get the ID for a specific platform."""
        return self.platform_ids.get(platform)

    def has_platform(self, platform: str) -> bool:
        """Check if this has an ID for the given platform."""
        return platform in self.platform_ids

    def __hash__(self) -> int:
        return hash((self.name.lower(), tuple(a.name.lower() for a in self.artists)))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Album):
            return False
        return (
                self.name.lower() == other.name.lower()
                and set(self.artists) == set(other.artists)
        )


@dataclass
class Song:
    """
    Platform-agnostic song representation.

    This is the core model for syncing. Contains all metadata needed to:
    1. Display the song to users
    2. Match the song across different platforms
    3. Track which platforms have this song saved

    Attributes:
        title: Song title
        artists: List of artists who performed the song
        album: Album the song appears on (optional for singles)
        duration_ms: Track length in milliseconds
        isrc: International Standard Recording Code - universal identifier
        explicit: Whether the song has explicit content
        platform_ids: Service-specific identifiers (e.g., Spotify ID, YouTube videoId)
        like_status: Current like status on source platform
        thumbnail_url: URL to song/album artwork
    """
    title: str
    artists: list[Artist]
    album: Album | None = None
    duration_ms: int | None = None
    isrc: str | None = None
    explicit: bool = False
    platform_ids: PlatformIds = field(default_factory=dict)
    like_status: LikeStatus = LikeStatus.NEUTRAL
    thumbnail_url: str | None = None

    @property
    def primary_artist(self) -> Artist | None:
        """Returns the first/main artist, if any."""
        return self.artists[0] if self.artists else None

    @property
    def artist_names(self) -> str:
        """Returns comma-separated artist names for display."""
        return ", ".join(a.name for a in self.artists)

    @property
    def duration_formatted(self) -> str:
        """Returns duration as 'MM:SS' string."""
        if self.duration_ms is None:
            return ""
        total_seconds = self.duration_ms // 1000
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:02d}"

    def has_platform(self, platform: str) -> bool:
        """Check if this song has an ID for the given platform."""
        return platform in self.platform_ids

    def get_platform_id(self, platform: str) -> str | None:
        """Get the ID for a specific platform."""
        return self.platform_ids.get(platform)

    def __hash__(self) -> int:
        # Use ISRC if available (most reliable), otherwise title + artists
        if self.isrc:
            return hash(self.isrc)
        return hash((self.title.lower(), tuple(a.name.lower() for a in self.artists)))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Song):
            return False
        # ISRC match is definitive
        if self.isrc and other.isrc:
            return self.isrc == other.isrc
        # Fall back to title + artist matching
        return (
                self.title.lower() == other.title.lower()
                and set(self.artists) == set(other.artists)
        )


@dataclass
class Playlist:
    """
    Platform-agnostic playlist representation.

    Attributes:
        name: Playlist title
        description: Playlist description
        songs: List of songs in the playlist
        owner: Name of playlist owner/creator
        is_public: Whether the playlist is publicly visible
        platform_ids: Service-specific identifiers
        thumbnail_url: URL to playlist artwork
        song_count: Total number of songs (may differ from len(songs) if not fully loaded)
    """
    name: str
    description: str = ""
    songs: list[Song] = field(default_factory=list)
    owner: str | None = None
    is_public: bool = True
    platform_ids: PlatformIds = field(default_factory=dict)
    thumbnail_url: str | None = None
    song_count: int | None = None

    def add_song(self, song: Song) -> None:
        """Add a song to the playlist."""
        self.songs.append(song)

    def remove_song(self, song: Song) -> bool:
        """Remove a song from the playlist. Returns True if found and removed."""
        try:
            self.songs.remove(song)
            return True
        except ValueError:
            return False

    def get_platform_id(self, platform: str) -> str | None:
        """Get the ID for a specific platform."""
        return self.platform_ids.get(platform)

    def has_platform(self, platform: str) -> bool:
        """Check if this has an ID for the given platform."""
        return platform in self.platform_ids

    def __len__(self) -> int:
        return len(self.songs)

    def __iter__(self):
        return iter(self.songs)


@dataclass
class SyncResult:
    """
    Result of a sync operation between two platforms.

    Attributes:
        source_platform: Platform songs were synced FROM
        target_platform: Platform songs were synced TO
        songs_synced: Songs successfully added to target
        songs_already_present: Songs that were already on target
        songs_not_found: Songs that couldn't be found on target platform
        songs_failed: Songs that failed to sync (API errors, etc.)
    """
    source_platform: str
    target_platform: str
    songs_synced: list[Song] = field(default_factory=list)
    songs_already_present: list[Song] = field(default_factory=list)
    songs_not_found: list[Song] = field(default_factory=list)
    songs_failed: list[tuple[Song, str]] = field(default_factory=list)  # (song, error_message)

    @property
    def total_processed(self) -> int:
        return (
                len(self.songs_synced)
                + len(self.songs_already_present)
                + len(self.songs_not_found)
                + len(self.songs_failed)
        )

    @property
    def success_rate(self) -> float:
        """Returns percentage of songs successfully synced or already present."""
        if self.total_processed == 0:
            return 0.0
        successful = len(self.songs_synced) + len(self.songs_already_present)
        return (successful / self.total_processed) * 100

    def summary(self) -> str:
        """Returns a human-readable summary of the sync result."""
        return (
            f"Sync from {self.source_platform} → {self.target_platform}:\n"
            f"  ✓ Synced: {len(self.songs_synced)}\n"
            f"  ○ Already present: {len(self.songs_already_present)}\n"
            f"  ✗ Not found: {len(self.songs_not_found)}\n"
            f"  ! Failed: {len(self.songs_failed)}\n"
            f"  Success rate: {self.success_rate:.1f}%"
        )


@dataclass
class MatchResult:
    """
    Result of attempting to match a song on a target platform.

    Attributes:
        source_song: The original song being matched
        matched_song: The song found on target platform (None if not found)
        confidence: Match confidence score (0.0 - 1.0)
        match_method: How the match was made (isrc, exact_title, fuzzy, etc.)
    """
    source_song: Song
    matched_song: Song | None = None
    confidence: float = 0.0
    match_method: str = ""

    @property
    def is_match(self) -> bool:
        return self.matched_song is not None

    @property
    def is_high_confidence(self) -> bool:
        """Returns True if confidence is above 0.9 (90%)."""
        return self.confidence >= 0.9