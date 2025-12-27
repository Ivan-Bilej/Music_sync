# API Reference

Use Music Sync programmatically in your Python code.

## Quick Start

```python
from music_sync.services.spotify import SpotifyService
from music_sync.services.youtube_music import YouTubeMusicService
from music_sync.core import SyncEngine

# Initialize services
spotify = SpotifyService(client_id="your_client_id")
youtube = YouTubeMusicService()

# Authenticate
spotify.authenticate()
youtube.authenticate_browser()

# Sync
engine = SyncEngine(source=spotify, target=youtube)
result = engine.sync_liked_songs()
```

---

## Models

### Song

Represents a track from any platform.

```python
from music_sync.core import Song, Artist, Album, LikeStatus

song = Song(
    title="Never Gonna Give You Up",
    artists=[Artist(name="Rick Astley")],
    album=Album(name="Whenever You Need Somebody"),
    duration_ms=213573,
    isrc="GBARL9300135",
    platform_ids={"spotify": "4uLU6hMCjMI75M1A2tKUQC"},
    like_status=LikeStatus.LIKED,
    explicit=False,
    thumbnail_url="https://i.scdn.co/image/..."
)
```

**Attributes:**

| Attribute | Type | Description |
|-----------|------|-------------|
| `title` | `str` | Track title |
| `artists` | `list[Artist]` | List of artists |
| `album` | `Album \| None` | Album information |
| `duration_ms` | `int \| None` | Duration in milliseconds |
| `isrc` | `str \| None` | International Standard Recording Code |
| `platform_ids` | `dict[str, str]` | Platform-specific IDs |
| `like_status` | `LikeStatus` | LIKED, DISLIKED, or NEUTRAL |
| `explicit` | `bool` | Explicit content flag |
| `thumbnail_url` | `str \| None` | Album/track artwork URL |

**Properties:**

```python
song.primary_artist      # First artist or None
song.artist_names        # "Rick Astley" or "Artist1, Artist2"
song.duration_formatted  # "3:33"
```

**Methods:**

```python
song.has_platform("spotify")           # True/False
song.get_platform_id("spotify")        # "4uLU6hMCjMI75M1A2tKUQC" or None
song.set_platform_id("youtube", "xyz") # Add platform ID
```

### Artist

```python
from music_sync.core import Artist

artist = Artist(
    name="Rick Astley",
    platform_ids={"spotify": "0gxyHStUsqpMadRV0Di1Qt"}
)
```

| Attribute | Type | Description |
|-----------|------|-------------|
| `name` | `str` | Artist name |
| `platform_ids` | `dict[str, str]` | Platform-specific IDs |

### Album

```python
from music_sync.core import Album
from datetime import date

album = Album(
    name="Whenever You Need Somebody",
    artist=artist,
    release_date=date(1987, 11, 12),
    platform_ids={"spotify": "6N9PS4QXF1D0OWPk0Sxtb4"}
)
```

| Attribute | Type | Description |
|-----------|------|-------------|
| `name` | `str` | Album name |
| `artist` | `Artist \| None` | Album artist |
| `release_date` | `date \| None` | Release date |
| `platform_ids` | `dict[str, str]` | Platform-specific IDs |

### Playlist

```python
from music_sync.core import Playlist

playlist = Playlist(
    name="My Favorites",
    description="Best songs ever",
    songs=[song1, song2, song3],
    song_count=3,
    platform_ids={"spotify": "37i9dQZF1DXcBWIGoYBM5M"}
)
```

| Attribute | Type | Description |
|-----------|------|-------------|
| `name` | `str` | Playlist name |
| `description` | `str \| None` | Playlist description |
| `songs` | `list[Song]` | Songs in playlist |
| `song_count` | `int \| None` | Total song count |
| `owner` | `str \| None` | Playlist owner |
| `platform_ids` | `dict[str, str]` | Platform-specific IDs |
| `thumbnail_url` | `str \| None` | Playlist cover image |

### LikeStatus

```python
from music_sync.core import LikeStatus

LikeStatus.LIKED      # User liked the song
LikeStatus.DISLIKED   # User disliked the song
LikeStatus.NEUTRAL    # No rating

# Convert from platform format
status = LikeStatus.from_youtube("LIKE")  # LikeStatus.LIKED

# Convert to platform format
status.to_youtube()  # "LIKE"
```

---

## Services

### SpotifyService

```python
from music_sync.services.spotify import SpotifyService

spotify = SpotifyService(
    client_id="your_client_id",
    redirect_uri="http://127.0.0.1:8888/callback"  # optional
)
```

**Authentication:**

```python
# Check if already authenticated
if not spotify.is_authenticated:
    spotify.authenticate()  # Opens browser

# Get current user info
user = spotify.get_current_user()
print(f"Logged in as: {user['display_name']}")
```

**Liked Songs:**

```python
# Get all liked songs
songs = spotify.get_liked_songs()

# Get with limit
songs = spotify.get_liked_songs(limit=50)

# Like a song
spotify.like_song(song)

# Unlike a song
spotify.unlike_song(song)

# Check if song is liked
is_liked = spotify.is_song_liked(song)
```

**Search:**

```python
# Search for songs
results = spotify.search_songs("Never Gonna Give You Up", limit=10)

# Search returns list of Song objects
for song in results:
    print(f"{song.title} - {song.artist_names}")
```

**Playlists:**

```python
# Get user's playlists
playlists = spotify.get_playlists()

# Get playlist songs
songs = spotify.get_playlist_songs(playlist, limit=100)

# Create playlist
new_playlist = spotify.create_playlist(
    name="My New Playlist",
    description="Created by Music Sync"
)

# Add songs to playlist
spotify.add_songs_to_playlist(playlist, [song1, song2, song3])
```

**Advanced:**

```python
# Get song by ISRC
song = spotify.get_song_by_isrc("GBARL9300135")

# Clear auth cache (force re-login)
spotify.clear_auth_cache()
```

### YouTubeMusicService

```python
from music_sync.services.youtube_music import YouTubeMusicService

youtube = YouTubeMusicService(
    client_id="your_client_id",        # Optional for browser auth
    client_secret="your_client_secret"  # Optional for browser auth
)
```

**Authentication:**

```python
# Browser authentication (recommended)
youtube.authenticate_browser()

# OAuth authentication
youtube.authenticate()

# Check status
youtube.is_authenticated  # True/False
```

**Liked Songs:**

```python
# Get liked songs
songs = youtube.get_liked_songs(limit=100)

# Like a song
youtube.like_song(song)

# Unlike a song  
youtube.unlike_song(song)
```

**Search:**

```python
results = youtube.search_songs("Bohemian Rhapsody", limit=10)
```

**Playlists:**

```python
playlists = youtube.get_playlists()

new_playlist = youtube.create_playlist(
    name="My Playlist",
    description="Created by Music Sync"
)

youtube.add_songs_to_playlist(playlist, [song1, song2])
```

---

## Matcher

Match songs across platforms.

```python
from music_sync.core import SongMatcher, MatchConfig

matcher = SongMatcher(
    target_service=youtube,
    config=MatchConfig(
        use_isrc=True,          # Try ISRC matching first
        use_fuzzy=True,         # Fall back to fuzzy matching
        min_confidence=0.7,     # 70% minimum confidence
        search_limit=5          # Check top 5 search results
    )
)
```

**Match a single song:**

```python
result = matcher.match(spotify_song)

if result.matched_song:
    print(f"Found: {result.matched_song.title}")
    print(f"Confidence: {result.confidence:.0%}")
    print(f"Method: {result.match_method}")  # "isrc", "exact", "fuzzy"
else:
    print("No match found")
```

**Match multiple songs:**

```python
def on_progress(current, total):
    print(f"Matching: {current}/{total}")

results = matcher.match_many(songs, progress_callback=on_progress)

for result in results:
    if result.matched_song:
        print(f"✓ {result.source_song.title} → {result.matched_song.title}")
    else:
        print(f"✗ {result.source_song.title} - not found")
```

**Get match statistics:**

```python
from music_sync.core import get_match_stats

stats = get_match_stats(results)
print(f"Total: {stats['total']}")
print(f"Matched: {stats['matched']}")
print(f"Not found: {stats['not_found']}")
print(f"Match rate: {stats['match_rate']:.0%}")
print(f"By method: {stats['by_method']}")
print(f"Avg confidence: {stats['avg_confidence']:.0%}")
```

### MatchResult

```python
from music_sync.core import MatchResult

# Returned by matcher.match()
result = MatchResult(
    source_song=spotify_song,
    matched_song=youtube_song,  # or None
    confidence=0.95,
    match_method="exact"  # "isrc", "exact", "fuzzy", "not_found"
)
```

---

## Sync Engine

Orchestrate full sync operations.

```python
from music_sync.core import SyncEngine, SyncOptions, MatchConfig

engine = SyncEngine(
    source=spotify,
    target=youtube,
    options=SyncOptions(
        dry_run=False,
        match_config=MatchConfig(min_confidence=0.7),
        skip_unmatched=True,
        limit=None  # Sync all
    )
)
```

**Sync liked songs:**

```python
# Full sync
result = engine.sync_liked_songs()

# With limit
result = engine.sync_liked_songs(limit=100)

# Dry run (preview only)
result = engine.sync_liked_songs(dry_run=True)

# Check results
print(f"Synced: {len(result.songs_synced)}")
print(f"Already present: {len(result.songs_already_present)}")
print(f"Not found: {len(result.songs_not_found)}")
print(f"Failed: {len(result.songs_failed)}")
```

**Progress callback:**

```python
from music_sync.core import SyncProgress

def on_progress(progress: SyncProgress):
    print(f"[{progress.phase}] {progress.current}/{progress.total}")
    print(f"  {progress.message}")

engine.set_progress_callback(on_progress)
result = engine.sync_liked_songs()
```

**Preview sync:**

```python
preview = engine.preview_sync(limit=50)

print(f"Would sync: {preview['would_sync']}")
print(f"Already present: {preview['already_present']}")
print(f"Not found: {preview['not_found']}")

for song in preview['songs_to_sync']:
    print(f"  • {song['title']} - {song['artist']}")
```

**Compare libraries:**

```python
diff = engine.get_diff(limit=500)

print(f"Only in {engine.source.name}: {diff['only_in_source']}")
print(f"Only in {engine.target.name}: {diff['only_in_target']}")
print(f"In both: {diff['in_both']}")
```

### SyncResult

```python
from music_sync.core import SyncResult

result = SyncResult(
    source_platform="spotify",
    target_platform="youtube_music",
    songs_synced=[...],
    songs_already_present=[...],
    songs_not_found=[...],
    songs_failed=[(song, "Error message"), ...]
)

# Properties
result.total_processed    # Total songs processed
result.success_rate       # Percentage synced + already present

# Summary
print(result.summary())
```

---

## Convenience Functions

```python
from music_sync.core import create_sync_engine

# Quick setup with common options
engine = create_sync_engine(
    source=spotify,
    target=youtube,
    dry_run=False,
    use_fuzzy=True,
    min_confidence=0.7
)
```

---

## Error Handling

```python
from music_sync.services.spotify.exceptions import (
    SpotifyAPIError,
    SpotifyAuthError
)
from music_sync.services.youtube_music.exceptions import (
    YouTubeMusicAPIError,
    YouTubeMusicAuthError
)

try:
    songs = spotify.get_liked_songs()
except SpotifyAuthError as e:
    print(f"Authentication failed: {e}")
    spotify.authenticate()
except SpotifyAPIError as e:
    print(f"API error: {e}")
```

---

## Complete Example

```python
"""
Sync liked songs from Spotify to YouTube Music.
"""
from music_sync.services.spotify import SpotifyService
from music_sync.services.youtube_music import YouTubeMusicService
from music_sync.core import SyncEngine, SyncOptions, MatchConfig

def main():
    # Initialize
    spotify = SpotifyService(client_id="your_client_id")
    youtube = YouTubeMusicService()
    
    # Authenticate
    if not spotify.is_authenticated:
        print("Please authenticate with Spotify...")
        spotify.authenticate()
    
    if not youtube.is_authenticated:
        print("Please authenticate with YouTube Music...")
        youtube.authenticate_browser()
    
    # Configure sync
    options = SyncOptions(
        dry_run=False,
        match_config=MatchConfig(
            use_isrc=True,
            use_fuzzy=True,
            min_confidence=0.75
        )
    )
    
    engine = SyncEngine(
        source=spotify,
        target=youtube,
        options=options
    )
    
    # Progress tracking
    def on_progress(p):
        if p.phase == "sync":
            print(f"\r[{p.current}/{p.total}] {p.message[:50]}", end="")
    
    engine.set_progress_callback(on_progress)
    
    # Run sync
    print("Starting sync...")
    result = engine.sync_liked_songs(limit=100)
    print()
    
    # Report
    print("\n" + "=" * 50)
    print("Sync Complete!")
    print("=" * 50)
    print(f"✓ Synced: {len(result.songs_synced)}")
    print(f"• Already present: {len(result.songs_already_present)}")
    print(f"✗ Not found: {len(result.songs_not_found)}")
    print(f"⚠ Failed: {len(result.songs_failed)}")
    print(f"\nSuccess rate: {result.success_rate:.1f}%")
    
    # Show not found
    if result.songs_not_found:
        print("\nSongs not found on YouTube Music:")
        for song in result.songs_not_found[:10]:
            print(f"  - {song.title} - {song.artist_names}")

if __name__ == "__main__":
    main()
```