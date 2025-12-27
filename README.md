# Music Sync

Sync your liked songs and playlists between Spotify and YouTube Music.

```
music-sync sync run spotify youtube
```

I very much appreciate the developer of package ytmusicapi (`https://github.com/sigma67/ytmusicapi`) that actually allowed this idea to flourish more easily.

## Features

- **Sync liked songs** between Spotify ↔ YouTube Music
- **Smart matching** — ISRC codes, exact match, or fuzzy matching
- **Preview mode** — See what would sync before making changes
- **Diff view** — Compare libraries between platforms
- **CLI interface** — Simple command-line tool
- **Python API** — Use programmatically in your own scripts

## Installation

### Requirements

- Python 3.11+
- Spotify Developer account (free)
- Google account for YouTube Music

### Install

```bash
# Clone the repository
git clone https://github.com/yourusername/music-sync.git
cd music-sync

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate     # Windows

# Install
pip install -e .
```

## Quick Start

### 1. Set up Spotify credentials

1. Go to [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)
2. Create a new app
3. Add redirect URI: `http://127.0.0.1:8888/callback`
4. Copy your **Client ID**

### 2. Create `.env` file

```bash
cp .env.example .env
```

Edit `.env`:
```
SPOTIFY_CLIENT_ID=your_spotify_client_id_here
```

### 3. Authenticate both services

```bash
# Spotify (opens browser)
music-sync spotify auth

# YouTube Music (copy headers from browser)
music-sync youtube auth-browser
```

For YouTube Music, you'll need to:
1. Open https://music.youtube.com in your browser
2. Open Developer Tools (F12) → Network tab
3. Filter by `browse`
4. Click something in YouTube Music (a playlist, album, etc.)
5. Click on a `browse` request and copy the Request Headers
6. Paste when prompted

### 4. Sync your music!

```bash
# Preview what would sync (dry run)
music-sync sync preview spotify youtube

# Actually sync
music-sync sync run spotify youtube
```

## CLI Reference

### Spotify Commands

```bash
music-sync spotify auth                    # Authenticate with Spotify
music-sync spotify liked --limit 20        # List liked songs
music-sync spotify search "Never Gonna"    # Search for songs
music-sync spotify playlists               # List playlists
```

### YouTube Music Commands

```bash
music-sync youtube auth-browser            # Authenticate (recommended)
music-sync youtube auth                    # Authenticate via OAuth
music-sync youtube liked --limit 20        # List liked songs
music-sync youtube search "Bohemian"       # Search for songs
music-sync youtube playlists               # List playlists
```

### Sync Commands

```bash
# Preview sync (dry run)
music-sync sync preview spotify youtube
music-sync sync preview youtube spotify

# Run sync
music-sync sync run spotify youtube        # Spotify → YouTube Music
music-sync sync run youtube spotify        # YouTube Music → Spotify
music-sync sync run spotify youtube -y     # Skip confirmation

# Compare libraries
music-sync sync diff spotify youtube
```

### Options

| Option | Description |
|--------|-------------|
| `--limit N` | Process only N songs |
| `--min-confidence 0.7` | Match threshold (0.0-1.0) |
| `-y, --yes` | Skip confirmation prompt |

## Configuration

### Environment Variables

Create a `.env` file in the project root:

```bash
# Spotify (required)
SPOTIFY_CLIENT_ID=your_spotify_client_id

# YouTube Music OAuth (optional, only if using `youtube auth`)
YOUTUBE_CLIENT_ID=your_google_client_id
YOUTUBE_CLIENT_SECRET=your_google_client_secret
```

### Authentication Files

Tokens are stored in `~/.music_sync/`:
- `spotify_token.json` — Spotify OAuth token
- `youtube_music_browser.json` — YouTube Music browser auth
- `youtube_music_oauth.json` — YouTube Music OAuth token

To re-authenticate, delete the relevant file and run auth again.

## How Matching Works

When syncing songs, the matcher tries these strategies in order:

1. **ISRC Match (100% confidence)**
   - Uses International Standard Recording Code
   - Most reliable, but YouTube Music doesn't expose ISRCs

2. **Exact Match**
   - Same title + same artist name

3. **Fuzzy Match**
   - Similar title/artist using bigram similarity
   - Configurable confidence threshold (default: 70%)
   - Ignores common suffixes like "(Remastered)", "(Deluxe)", etc.

## Python API

Use the library programmatically:

```python
from music_sync.services.spotify import SpotifyService
from music_sync.services.youtube_music import YouTubeMusicService
from music_sync.core import SyncEngine, SyncOptions, MatchConfig

# Initialize services
spotify = SpotifyService(client_id="your_client_id")
youtube = YouTubeMusicService()

# Authenticate
spotify.authenticate()
youtube.authenticate_browser()

# Get liked songs
spotify_songs = spotify.get_liked_songs(limit=50)
youtube_songs = youtube.get_liked_songs(limit=50)

# Search
results = spotify.search_songs("Never Gonna Give You Up")

# Sync
engine = SyncEngine(source=spotify, target=youtube)
result = engine.sync_liked_songs(limit=100)

print(f"Synced: {len(result.songs_synced)}")
print(f"Already present: {len(result.songs_already_present)}")
print(f"Not found: {len(result.songs_not_found)}")
```

### Custom Matching

```python
from music_sync.core import SongMatcher, MatchConfig

matcher = SongMatcher(
    target_service=youtube,
    config=MatchConfig(
        use_isrc=True,
        use_fuzzy=True,
        min_confidence=0.8,  # Stricter matching
        search_limit=10,
    ),
)

result = matcher.match(spotify_song)
if result.matched_song:
    print(f"Found: {result.matched_song.title}")
    print(f"Confidence: {result.confidence:.0%}")
    print(f"Method: {result.match_method}")
```

## Troubleshooting

### Spotify: "INVALID_CLIENT: Invalid redirect URI"

Make sure you added the exact redirect URI in Spotify Dashboard:
```
http://127.0.0.1:8888/callback
```
Note: Use `127.0.0.1`, not `localhost`.

### YouTube Music: "400 Bad Request" errors

OAuth can be unreliable. Use browser authentication instead:
```bash
music-sync youtube auth-browser
```

### YouTube Music: "x-goog-authuser header missing"

You copied headers from the wrong request. Make sure to:
1. Filter Network tab by `browse`
2. Click something in YouTube Music to trigger an API call
3. Copy headers from a `browse?key=...` request, not the initial page load

### Songs not found on target platform

Some songs may not be available on both platforms. The sync will skip these and report them as "not found". You can lower the match confidence to find more matches:
```bash
music-sync sync run spotify youtube --min-confidence 0.5
```

### Re-authenticate

Delete the token file and run auth again:
```bash
# Spotify
rm ~/.music_sync/spotify_token.json
music-sync spotify auth

# YouTube Music
rm ~/.music_sync/youtube_music_browser.json
music-sync youtube auth-browser
```

## Project Structure

```
music_sync/
├── src/music_sync/
│   ├── cli.py                 # Command-line interface
│   ├── core/
│   │   ├── models.py          # Song, Artist, Playlist models
│   │   ├── matcher.py         # Cross-platform song matching
│   │   └── sync_engine.py     # Sync orchestration
│   └── services/
│       ├── base.py            # MusicService interface
│       ├── spotify/           # Spotify implementation
│       └── youtube_music/     # YouTube Music implementation
├── tests/                     # Test suite
├── .env.example               # Environment template
└── pyproject.toml             # Package configuration
```

## Adding New Services

To add support for a new platform (e.g., Apple Music, Tidal):

1. Create `services/new_platform/` directory
2. Implement `MusicService` interface in `client.py`
3. Add authentication in `auth.py`
4. Export from `__init__.py`
5. Add CLI commands

See [docs/adding-services.md](docs/adding-services.md) for the complete guide.

## Documentation

| Document | Description |
|----------|-------------|
| [docs/architecture.md](docs/architecture.md) | System design and data flow |
| [docs/api-reference.md](docs/api-reference.md) | Python API documentation |
| [docs/adding-services.md](docs/adding-services.md) | Guide to add new platforms |

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## License

PolyForm Noncommercial License 1.0.0 - see [LICENSE](LICENSE) for details.

**In short:** Free for personal use, hobby projects, education, and non-profits. Commercial use requires separate permission.

## Acknowledgments

- [ytmusicapi](https://github.com/sigma67/ytmusicapi) — Unofficial YouTube Music API
- [Spotify Web API](https://developer.spotify.com/documentation/web-api) — Official Spotify API
