# Architecture

This document explains how Music Sync is structured internally.

## Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                           CLI                                    │
│                        (cli.py)                                  │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       Sync Engine                                │
│                    (sync_engine.py)                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │   Fetch     │→ │   Match     │→ │   Sync (like/add)       │  │
│  │   Source    │  │   Songs     │  │   to Target             │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└────────┬────────────────┬───────────────────┬───────────────────┘
         │                │                   │
         ▼                ▼                   ▼
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Matcher   │    │   Source    │    │   Target    │
│ (matcher.py)│    │   Service   │    │   Service   │
└─────────────┘    └──────┬──────┘    └──────┬──────┘
                          │                  │
                          ▼                  ▼
                   ┌─────────────────────────────┐
                   │      MusicService           │
                   │      (base.py)              │
                   │  - get_liked_songs()        │
                   │  - search_songs()           │
                   │  - like_song()              │
                   │  - get_playlists()          │
                   └─────────────────────────────┘
                          │                  │
              ┌───────────┴───────┐   ┌──────┴───────┐
              ▼                   ▼   ▼              ▼
       ┌──────────┐        ┌──────────────┐    ┌─────────┐
       │ Spotify  │        │YouTube Music │    │ Future  │
       │ Service  │        │   Service    │    │Services │
       └──────────┘        └──────────────┘    └─────────┘
```

## Core Components

### 1. Models (`core/models.py`)

Platform-agnostic data structures that represent music across all services.

```python
@dataclass
class Song:
    title: str
    artists: list[Artist]
    album: Album | None
    duration_ms: int | None
    isrc: str | None              # Universal identifier
    platform_ids: PlatformIds     # {"spotify": "abc", "youtube_music": "xyz"}
    like_status: LikeStatus

@dataclass
class Artist:
    name: str
    platform_ids: PlatformIds

@dataclass
class Album:
    name: str
    artist: Artist | None
    release_date: date | None
    platform_ids: PlatformIds

@dataclass
class Playlist:
    name: str
    songs: list[Song]
    platform_ids: PlatformIds
```

**Key design decisions:**

- **`platform_ids`**: Dict storing IDs for each platform. A song can have `{"spotify": "4uLU6...", "youtube_music": "dQw4w..."}`. This allows tracking the same song across services.

- **`isrc`**: International Standard Recording Code. The best way to match songs across platforms since it's a universal identifier for recordings. However, not all platforms expose it (YouTube Music doesn't).

- **`LikeStatus`**: Enum with conversion methods for each platform's rating system.

### 2. MusicService Interface (`services/base.py`)

Abstract base class that all platform implementations must follow.

```python
class MusicService(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...
    
    @property
    @abstractmethod
    def is_authenticated(self) -> bool: ...
    
    @abstractmethod
    def authenticate(self) -> None: ...
    
    @abstractmethod
    def get_liked_songs(self, limit: int | None = None) -> list[Song]: ...
    
    @abstractmethod
    def like_song(self, song: Song) -> bool: ...
    
    @abstractmethod
    def unlike_song(self, song: Song) -> bool: ...
    
    @abstractmethod
    def search_songs(self, query: str, limit: int = 10) -> list[Song]: ...
    
    @abstractmethod
    def get_playlists(self) -> list[Playlist]: ...
```

**Why an interface?**

- Swap services without changing sync logic
- Easy to add new platforms
- Testable with mock implementations

### 3. Matcher (`core/matcher.py`)

Finds matching songs across platforms using multiple strategies.

```
┌─────────────────────────────────────────────────────────┐
│                    Matching Pipeline                     │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  Source Song ──┬──► ISRC Lookup ──► Found? ──► Return   │
│                │         │                               │
│                │         ▼ No                            │
│                │                                         │
│                ├──► Search by Title+Artist               │
│                │         │                               │
│                │         ▼                               │
│                │    Compare Results                      │
│                │         │                               │
│                │         ▼                               │
│                │    ┌─────────────┐                      │
│                │    │Exact Match? │──Yes──► Return       │
│                │    └──────┬──────┘                      │
│                │           │ No                          │
│                │           ▼                             │
│                │    ┌─────────────┐                      │
│                │    │Fuzzy Match? │──Yes──► Return       │
│                │    │(>threshold) │                      │
│                │    └──────┬──────┘                      │
│                │           │ No                          │
│                │           ▼                             │
│                └──────► Not Found                        │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

**Matching strategies:**

| Strategy | Confidence | Method |
|----------|------------|--------|
| ISRC | 100% | Direct lookup by universal ID |
| Exact | 95%+ | Normalized title + artist match |
| Fuzzy | 70-95% | Bigram similarity on title/artist |

**Normalization:**

Before comparing, strings are normalized:
- Lowercase
- Remove suffixes: "(Remastered)", "(Deluxe Edition)", "[Explicit]", etc.
- Trim whitespace

**Similarity calculation:**

```python
def _calculate_similarity(self, source: Song, candidate: Song) -> float:
    title_score = string_similarity(source.title, candidate.title)
    artist_score = string_similarity(source.artist, candidate.artist)
    
    # Weighted: title matters more
    confidence = (title_score * 0.6) + (artist_score * 0.4)
    
    # Bonus for matching duration (within 3 seconds)
    if abs(source.duration_ms - candidate.duration_ms) < 3000:
        confidence += 0.1
    
    return min(1.0, confidence)
```

### 4. Sync Engine (`core/sync_engine.py`)

Orchestrates the full sync process.

```
┌────────────────────────────────────────────────────────────────┐
│                      Sync Process                               │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Phase 1: Fetch Source                                          │
│  ─────────────────────                                          │
│  source.get_liked_songs(limit) ──► [Song, Song, Song, ...]     │
│                                                                 │
│  Phase 2: Fetch Target Library                                  │
│  ────────────────────────────                                   │
│  target.get_liked_songs() ──► Build lookup set of IDs          │
│                                                                 │
│  Phase 3: Match & Sync                                          │
│  ────────────────────────                                       │
│  For each source song:                                          │
│    1. matcher.match(song) ──► MatchResult                       │
│    2. If not found ──► Add to not_found list                    │
│    3. If already in target ──► Add to already_present list      │
│    4. If new:                                                   │
│       - dry_run=True  ──► Add to synced list (no API call)     │
│       - dry_run=False ──► target.like_song() ──► Track result  │
│                                                                 │
│  Return: SyncResult                                             │
│    - songs_synced: [...]                                        │
│    - songs_already_present: [...]                               │
│    - songs_not_found: [...]                                     │
│    - songs_failed: [(song, error), ...]                         │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

**Why fetch target library first?**

To avoid unnecessary API calls. If a song is already liked on target, we skip it instead of trying to like it again.

### 5. Service Implementations

#### Spotify (`services/spotify/`)

```
spotify/
├── __init__.py      # Exports SpotifyService
├── auth.py          # OAuth 2.0 with PKCE
├── client.py        # SpotifyService implementation
├── constants.py     # API URLs, limits, scopes
└── exceptions.py    # SpotifyAPIError, SpotifyAuthError
```

**Authentication flow:**
1. Generate PKCE code verifier + challenge
2. Open browser to Spotify auth URL
3. User approves, redirected to `127.0.0.1:8888/callback`
4. Local server captures auth code
5. Exchange code for access + refresh tokens
6. Tokens saved to `~/.music_sync/spotify_token.json`

**API interaction:**
- Uses `requests` library directly (no SDK)
- Handles rate limiting with exponential backoff
- Automatic token refresh on 401

#### YouTube Music (`services/youtube_music/`)

```
youtube_music/
├── __init__.py      # Exports YouTubeMusicService
├── auth.py          # OAuth + browser auth
├── client.py        # YouTubeMusicService implementation
├── constants.py     # Playlist IDs, limits, ratings
└── exceptions.py    # YouTubeMusicAPIError, YouTubeMusicAuthError
```

**Authentication methods:**

1. **Browser auth (recommended):**
   - User copies request headers from browser DevTools
   - Headers contain session cookies
   - More reliable but expires when browser session ends

2. **OAuth (can be flaky):**
   - Device code flow (like TV apps)
   - User visits URL, enters code
   - Gets refresh token for long-term access

**Wraps `ytmusicapi`:**
- Unofficial library that reverse-engineers YouTube Music's web API
- Our client translates between ytmusicapi's format and our models

## Data Flow Example

**Syncing "Never Gonna Give You Up" from Spotify to YouTube Music:**

```
1. CLI: music-sync sync run spotify youtube

2. SyncEngine.sync_liked_songs():
   
3. Fetch from Spotify:
   GET /v1/me/tracks
   Response: {
     "items": [{
       "track": {
         "id": "4uLU6hMCjMI75M1A2tKUQC",
         "name": "Never Gonna Give You Up",
         "artists": [{"name": "Rick Astley"}],
         "album": {"name": "Whenever You Need Somebody"},
         "duration_ms": 213573,
         "external_ids": {"isrc": "GBARL9300135"}
       }
     }]
   }
   
   Converted to:
   Song(
     title="Never Gonna Give You Up",
     artists=[Artist(name="Rick Astley")],
     isrc="GBARL9300135",
     platform_ids={"spotify": "4uLU6hMCjMI75M1A2tKUQC"}
   )

4. Matcher searches YouTube Music:
   ytmusic.search("Never Gonna Give You Up Rick Astley", filter="songs")
   
   Returns candidates, finds best match:
   Song(
     title="Never Gonna Give You Up",
     artists=[Artist(name="Rick Astley")],
     platform_ids={"youtube_music": "dQw4w9WgXcQ"}
   )
   
   Confidence: 0.95 (exact match)

5. Check if already liked:
   - Fetch target library, build ID set
   - "youtube_music:dQw4w9WgXcQ" not in set

6. Like on YouTube Music:
   ytmusic.rate_song(videoId="dQw4w9WgXcQ", rating="LIKE")

7. Return result:
   SyncResult(
     songs_synced=[song],
     songs_already_present=[],
     songs_not_found=[],
     songs_failed=[]
   )
```

## Error Handling

Each layer has specific exception types:

```
MusicSyncError (base)
├── SpotifyAPIError
├── SpotifyAuthError
├── YouTubeMusicAPIError
└── YouTubeMusicAuthError
```

**Sync engine catches exceptions per-song:**
- One failed song doesn't stop the whole sync
- Errors collected in `SyncResult.songs_failed`

## Configuration

**Environment variables** loaded from `.env`:
```
SPOTIFY_CLIENT_ID
YOUTUBE_CLIENT_ID
YOUTUBE_CLIENT_SECRET
```

**Token storage** in `~/.music_sync/`:
```
spotify_token.json
youtube_music_browser.json
youtube_music_oauth.json
```

## Future Considerations

**Adding new services:**
- Implement `MusicService` interface
- Add platform-specific auth
- Map API responses to common models

**Playlist sync:**
- Models already support playlists
- Need to implement `sync_playlist()` in SyncEngine
- Handle playlist creation on target

**Bidirectional sync:**
- `SyncDirection.BIDIRECTIONAL` enum exists
- Would need conflict resolution strategy
- "Newest wins" or "union" merge strategies

**Better fuzzy matching:**
- Could integrate `rapidfuzz` library
- Levenshtein distance instead of bigrams
- Phonetic matching for misspellings