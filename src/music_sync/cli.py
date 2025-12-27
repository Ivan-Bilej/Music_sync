"""
CLI for testing music service implementations.

Usage:
    python -m music_sync spotify auth
    python -m music_sync spotify liked --limit 10
    python -m music_sync spotify search "Never Gonna Give You Up"

    python -m music_sync youtube auth
    python -m music_sync youtube liked --limit 10
    python -m music_sync youtube search "Bohemian Rhapsody"

Setup:
    1. Copy .env.example to .env
    2. Fill in your API credentials
    3. Run commands above
"""

import argparse
import sys
import os
from pathlib import Path


def load_dotenv(debug: bool = False) -> bool:
    """
    Load environment variables from .env file.

    Searches current directory and project root for .env file.
    Only sets variables that aren't already in the environment.

    Args:
        debug: If True, print paths being searched

    Returns:
        True if .env file was found and loaded, False otherwise
    """
    # Look for .env in current directory and parent directories
    env_paths = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent.parent.parent / ".env",  # project root
    ]

    if debug:
        print("Searching for .env in:")
        for p in env_paths:
            print(f"  {p} (exists: {p.exists()})")

    for env_path in env_paths:
        if env_path.exists():
            if debug:
                print(f"Loading: {env_path}")
            with open(env_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    # Skip comments and empty lines
                    if not line or line.startswith("#"):
                        continue
                    # Parse KEY=value
                    if "=" in line:
                        key, _, value = line.partition("=")
                        key = key.strip()
                        value = value.strip()
                        # Remove quotes if present
                        if value and value[0] in ('"', "'") and value[-1] == value[0]:
                            value = value[1:-1]
                        # Only set if not already in environment
                        if key not in os.environ:
                            os.environ[key] = value
                            if debug:
                                print(f"  Set {key}={'*' * min(len(value), 10)}")
            return True
    return False


# Load .env before imports that might need env vars
# Change debug=True to troubleshoot .env loading issues
load_dotenv(debug=False)

# Add src to path for development
sys.path.insert(0, str(Path(__file__).parent.parent))

from music_sync.services.spotify import SpotifyService
from music_sync.services.youtube_music import YouTubeMusicService
from music_sync.core.models import Song


def get_spotify_client() -> SpotifyService:
    """Create Spotify client from environment variables."""
    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    if not client_id:
        print("Error: SPOTIFY_CLIENT_ID not set")
        print()
        print("Setup:")
        print("  1. Copy .env.example to .env")
        print("  2. Get your client ID from https://developer.spotify.com/dashboard")
        print("  3. Add it to .env file")
        sys.exit(1)
    return SpotifyService(client_id=client_id)


def get_youtube_client(require_oauth_credentials: bool = True) -> YouTubeMusicService:
    """
    Create YouTube Music client.

    Args:
        require_oauth_credentials: If True, requires YOUTUBE_CLIENT_ID and SECRET.
                                   If False, allows browser auth without them.
    """
    client_id = os.environ.get("YOUTUBE_CLIENT_ID")
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET")

    if require_oauth_credentials and (not client_id or not client_secret):
        print("Error: YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET not set")
        print()
        print("Setup options:")
        print("  Option 1 - OAuth (requires Google Cloud credentials):")
        print("    1. Copy .env.example to .env")
        print("    2. Get credentials from https://console.cloud.google.com/apis/credentials")
        print("    3. Add them to .env file")
        print("    4. Run: music-sync youtube auth")
        print()
        print("  Option 2 - Browser auth (no credentials needed, more reliable):")
        print("    Run: music-sync youtube auth-browser")
        sys.exit(1)

    return YouTubeMusicService(client_id=client_id, client_secret=client_secret)


def print_song(song: Song, index: int | None = None) -> None:
    """Pretty print a song."""
    prefix = f"{index}. " if index is not None else ""
    artists = song.artist_names or "Unknown Artist"
    album = song.album.name if song.album else "Unknown Album"
    duration = ""
    if song.duration_ms:
        mins, secs = divmod(song.duration_ms // 1000, 60)
        duration = f" [{mins}:{secs:02d}]"

    print(f"{prefix}{song.title} - {artists}{duration}")
    print(f"   Album: {album}")
    if song.isrc:
        print(f"   ISRC: {song.isrc}")
    print(f"   IDs: {song.platform_ids}")
    print()


def print_songs(songs: list[Song], title: str = "Songs") -> None:
    """Pretty print a list of songs."""
    print(f"\n{'=' * 60}")
    print(f"{title} ({len(songs)} total)")
    print('=' * 60 + "\n")

    for i, song in enumerate(songs, 1):
        print_song(song, i)


# =============================================================================
# Spotify Commands
# =============================================================================

def spotify_auth(args: argparse.Namespace) -> None:
    """Authenticate with Spotify."""
    client = get_spotify_client()
    print("Starting Spotify authentication...")
    print("A browser window will open for authorization.\n")

    try:
        client.authenticate()
        print("\n✓ Successfully authenticated with Spotify!")
        print(f"  Authenticated: {client.is_authenticated}")
    except Exception as e:
        print(f"\n✗ Authentication failed: {e}")
        sys.exit(1)


def spotify_liked(args: argparse.Namespace) -> None:
    """List liked songs from Spotify."""
    client = get_spotify_client()

    if not client.is_authenticated:
        print("Not authenticated. Run 'spotify auth' first.")
        sys.exit(1)

    print(f"Fetching liked songs (limit: {args.limit})...")

    try:
        songs = client.get_liked_songs(limit=args.limit)
        print_songs(songs, "Spotify Liked Songs")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


def spotify_search(args: argparse.Namespace) -> None:
    """Search for songs on Spotify."""
    client = get_spotify_client()

    if not client.is_authenticated:
        print("Not authenticated. Run 'spotify auth' first.")
        sys.exit(1)

    query = " ".join(args.query)
    print(f"Searching for: '{query}'...")

    try:
        songs = client.search_songs(query, limit=args.limit)
        print_songs(songs, f"Search Results for '{query}'")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


def spotify_like(args: argparse.Namespace) -> None:
    """Like a song on Spotify (by searching first)."""
    client = get_spotify_client()

    if not client.is_authenticated:
        print("Not authenticated. Run 'spotify auth' first.")
        sys.exit(1)

    query = " ".join(args.query)
    print(f"Searching for: '{query}'...")

    try:
        songs = client.search_songs(query, limit=1)
        if not songs:
            print("No songs found.")
            sys.exit(1)

        song = songs[0]
        print(f"\nFound: {song.title} - {song.artist_names}")

        if client.like_song(song):
            print("✓ Song liked successfully!")
        else:
            print("✗ Failed to like song")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


def spotify_playlists(args: argparse.Namespace) -> None:
    """List playlists from Spotify."""
    client = get_spotify_client()

    if not client.is_authenticated:
        print("Not authenticated. Run 'spotify auth' first.")
        sys.exit(1)

    print("Fetching playlists...")

    try:
        playlists = client.get_playlists()
        print(f"\n{'=' * 60}")
        print(f"Spotify Playlists ({len(playlists)} total)")
        print('=' * 60 + "\n")

        for i, playlist in enumerate(playlists, 1):
            count = f" ({playlist.song_count} songs)" if playlist.song_count else ""
            print(f"{i}. {playlist.name}{count}")
            if playlist.description:
                print(f"   {playlist.description[:60]}...")
            print()
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


# =============================================================================
# YouTube Music Commands
# =============================================================================

def youtube_auth(args: argparse.Namespace) -> None:
    """Authenticate with YouTube Music using OAuth."""
    client = get_youtube_client(require_oauth_credentials=True)
    print("Starting YouTube Music OAuth authentication...")
    print("You'll need to visit a URL and enter a code.")
    print("\nNote: If you get 400 errors later, try 'youtube auth-browser' instead.\n")

    try:
        client.authenticate()
        print("\n✓ Successfully authenticated with YouTube Music!")
        print(f"  Authenticated: {client.is_authenticated}")
    except Exception as e:
        print(f"\n✗ Authentication failed: {e}")
        print("\nTip: Try 'music-sync youtube auth-browser' for more reliable auth.")
        sys.exit(1)


def youtube_auth_browser(args: argparse.Namespace) -> None:
    """Authenticate with YouTube Music using browser headers."""
    client = get_youtube_client(require_oauth_credentials=False)
    print("Starting YouTube Music browser authentication...")
    print("This method is more reliable than OAuth.\n")

    try:
        client.authenticate_browser()
        print("\n✓ Successfully authenticated with YouTube Music!")
        print(f"  Authenticated: {client.is_authenticated}")
    except Exception as e:
        print(f"\n✗ Authentication failed: {e}")
        sys.exit(1)


def youtube_liked(args: argparse.Namespace) -> None:
    """List liked songs from YouTube Music."""
    client = get_youtube_client(require_oauth_credentials=False)

    if not client.is_authenticated:
        print("Not authenticated. Run 'youtube auth' or 'youtube auth-browser' first.")
        sys.exit(1)

    print(f"Fetching liked songs (limit: {args.limit})...")

    try:
        songs = client.get_liked_songs(limit=args.limit)
        print_songs(songs, "YouTube Music Liked Songs")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


def youtube_search(args: argparse.Namespace) -> None:
    """Search for songs on YouTube Music."""
    client = get_youtube_client(require_oauth_credentials=False)

    if not client.is_authenticated:
        print("Not authenticated. Run 'youtube auth' or 'youtube auth-browser' first.")
        sys.exit(1)

    query = " ".join(args.query)
    print(f"Searching for: '{query}'...")

    try:
        songs = client.search_songs(query, limit=args.limit)
        print_songs(songs, f"Search Results for '{query}'")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


def youtube_like(args: argparse.Namespace) -> None:
    """Like a song on YouTube Music (by searching first)."""
    client = get_youtube_client(require_oauth_credentials=False)

    if not client.is_authenticated:
        print("Not authenticated. Run 'youtube auth' or 'youtube auth-browser' first.")
        sys.exit(1)

    query = " ".join(args.query)
    print(f"Searching for: '{query}'...")

    try:
        songs = client.search_songs(query, limit=1)
        if not songs:
            print("No songs found.")
            sys.exit(1)

        song = songs[0]
        print(f"\nFound: {song.title} - {song.artist_names}")

        if client.like_song(song):
            print("✓ Song liked successfully!")
        else:
            print("✗ Failed to like song")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


def youtube_playlists(args: argparse.Namespace) -> None:
    """List playlists from YouTube Music."""
    client = get_youtube_client(require_oauth_credentials=False)

    if not client.is_authenticated:
        print("Not authenticated. Run 'youtube auth' or 'youtube auth-browser' first.")
        sys.exit(1)

    print("Fetching playlists...")

    try:
        playlists = client.get_playlists()
        print(f"\n{'=' * 60}")
        print(f"YouTube Music Playlists ({len(playlists)} total)")
        print('=' * 60 + "\n")

        for i, playlist in enumerate(playlists, 1):
            count = f" ({playlist.song_count} songs)" if playlist.song_count else ""
            print(f"{i}. {playlist.name}{count}")
            if playlist.description:
                print(f"   {playlist.description[:60]}...")
            print()
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


# =============================================================================
# Sync Commands
# =============================================================================

def get_service(name: str) -> SpotifyService | YouTubeMusicService:
    """Get a music service by name."""
    if name == "spotify":
        return get_spotify_client()
    elif name == "youtube":
        return get_youtube_client(require_oauth_credentials=False)
    else:
        print(f"Error: Unknown service '{name}'")
        print("Available services: spotify, youtube")
        sys.exit(1)


def sync_preview(args: argparse.Namespace) -> None:
    """Preview sync without making changes."""
    from music_sync.core import SyncEngine, SyncOptions, MatchConfig

    source = get_service(args.source)
    target = get_service(args.target)

    if not source.is_authenticated:
        print(f"Error: {args.source} not authenticated")
        sys.exit(1)
    if not target.is_authenticated:
        print(f"Error: {args.target} not authenticated")
        sys.exit(1)

    print(f"\nSync Preview: {args.source} → {args.target}")
    print("=" * 60)

    options = SyncOptions(
        dry_run=True,
        match_config=MatchConfig(min_confidence=args.min_confidence),
    )
    engine = SyncEngine(source=source, target=target, options=options)

    # Progress callback
    def on_progress(progress):
        if progress.phase == "sync":
            print(f"\r  [{progress.current}/{progress.total}] {progress.message[:50]:<50}", end="", flush=True)
        else:
            print(f"  {progress.message}")

    engine.set_progress_callback(on_progress)

    print(f"\nFetching songs (limit: {args.limit or 'all'})...")
    result = engine.sync_liked_songs(limit=args.limit)
    print()  # New line after progress

    print(f"\n{'=' * 60}")
    print("Preview Results")
    print('=' * 60)
    print(f"  Would sync:      {len(result.songs_synced)}")
    print(f"  Already present: {len(result.songs_already_present)}")
    print(f"  Not found:       {len(result.songs_not_found)}")

    if result.songs_synced:
        print(f"\nSongs to sync (showing first 10):")
        for song in result.songs_synced[:10]:
            print(f"  • {song.title} - {song.artist_names}")

    if result.songs_not_found:
        print(f"\nSongs not found on {args.target} (showing first 10):")
        for song in result.songs_not_found[:10]:
            print(f"  ✗ {song.title} - {song.artist_names}")

    if result.songs_failed:
        print(f"\nWarnings/Errors:")
        for song, error in result.songs_failed[:5]:
            print(f"  ⚠ {song.title}: {error}")


def sync_run(args: argparse.Namespace) -> None:
    """Run sync operation."""
    from music_sync.core import SyncEngine, SyncOptions, MatchConfig

    source = get_service(args.source)
    target = get_service(args.target)

    if not source.is_authenticated:
        print(f"Error: {args.source} not authenticated")
        sys.exit(1)
    if not target.is_authenticated:
        print(f"Error: {args.target} not authenticated")
        sys.exit(1)

    print(f"\nSync: {args.source} → {args.target}")
    print("=" * 60)

    if not args.yes:
        confirm = input(f"This will like songs on {args.target}. Continue? [y/N] ")
        if confirm.lower() != 'y':
            print("Aborted.")
            return

    options = SyncOptions(
        dry_run=False,
        match_config=MatchConfig(min_confidence=args.min_confidence),
    )
    engine = SyncEngine(source=source, target=target, options=options)

    # Progress callback
    def on_progress(progress):
        if progress.phase == "sync":
            print(f"\r  [{progress.current}/{progress.total}] {progress.message[:50]:<50}", end="", flush=True)
        else:
            print(f"  {progress.message}")

    engine.set_progress_callback(on_progress)

    print(f"\nSyncing songs (limit: {args.limit or 'all'})...")
    result = engine.sync_liked_songs(limit=args.limit)
    print()  # New line after progress

    print(f"\n{'=' * 60}")
    print("Sync Results")
    print('=' * 60)
    print(f"  ✓ Synced:        {len(result.songs_synced)}")
    print(f"  • Already present: {len(result.songs_already_present)}")
    print(f"  ✗ Not found:     {len(result.songs_not_found)}")
    print(f"  ⚠ Failed:        {len(result.songs_failed)}")

    if result.songs_failed:
        print(f"\nErrors:")
        for song, error in result.songs_failed[:10]:
            print(f"  {song.title}: {error}")


def sync_diff(args: argparse.Namespace) -> None:
    """Show difference between two services."""
    from music_sync.core import SyncEngine, SyncOptions

    source = get_service(args.source)
    target = get_service(args.target)

    if not source.is_authenticated:
        print(f"Error: {args.source} not authenticated")
        sys.exit(1)
    if not target.is_authenticated:
        print(f"Error: {args.target} not authenticated")
        sys.exit(1)

    print(f"\nComparing: {args.source} vs {args.target}")
    print("=" * 60)

    engine = SyncEngine(source=source, target=target)

    print("Fetching libraries...")
    diff = engine.get_diff(limit=args.limit)

    print(f"\n{'=' * 60}")
    print("Library Comparison")
    print('=' * 60)
    print(f"  Only in {args.source}: {diff['only_in_source']}")
    print(f"  Only in {args.target}: {diff['only_in_target']}")
    print(f"  In both:              {diff['in_both']}")

    if diff['source_songs_to_sync']:
        print(f"\nSongs only in {args.source} (first 10):")
        for song in diff['source_songs_to_sync'][:10]:
            print(f"  → {song['title']} - {song['artist']}")

    if diff['target_songs_not_in_source']:
        print(f"\nSongs only in {args.target} (first 10):")
        for song in diff['target_songs_not_in_source'][:10]:
            print(f"  ← {song['title']} - {song['artist']}")


# =============================================================================
# Main CLI
# =============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Music Sync CLI - Sync music between streaming services",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Spotify
  %(prog)s spotify auth                    # Authenticate with Spotify
  %(prog)s spotify liked --limit 10        # List 10 liked songs
  %(prog)s spotify search "Rick Astley"    # Search for songs
  %(prog)s spotify playlists               # List playlists

  # YouTube Music
  %(prog)s youtube auth-browser            # Authenticate (browser, recommended)
  %(prog)s youtube liked --limit 10        # List 10 liked songs
  %(prog)s youtube search "Queen"          # Search for songs
  %(prog)s youtube playlists               # List playlists

  # Sync
  %(prog)s sync preview spotify youtube    # Preview sync from Spotify to YouTube
  %(prog)s sync run spotify youtube        # Sync liked songs: Spotify → YouTube
  %(prog)s sync run youtube spotify        # Sync liked songs: YouTube → Spotify
  %(prog)s sync diff spotify youtube       # Compare libraries

Environment Variables:
  SPOTIFY_CLIENT_ID       Spotify OAuth client ID
  YOUTUBE_CLIENT_ID       Google OAuth client ID (optional if using auth-browser)
  YOUTUBE_CLIENT_SECRET   Google OAuth client secret (optional if using auth-browser)
        """
    )

    subparsers = parser.add_subparsers(dest="service", help="Music service to use")

    # -------------------------------------------------------------------------
    # Spotify subcommands
    # -------------------------------------------------------------------------
    spotify_parser = subparsers.add_parser("spotify", help="Spotify commands")
    spotify_subparsers = spotify_parser.add_subparsers(dest="command")

    # spotify auth
    spotify_auth_parser = spotify_subparsers.add_parser("auth", help="Authenticate with Spotify")
    spotify_auth_parser.set_defaults(func=spotify_auth)

    # spotify liked
    spotify_liked_parser = spotify_subparsers.add_parser("liked", help="List liked songs")
    spotify_liked_parser.add_argument("--limit", type=int, default=10, help="Number of songs to fetch")
    spotify_liked_parser.set_defaults(func=spotify_liked)

    # spotify search
    spotify_search_parser = spotify_subparsers.add_parser("search", help="Search for songs")
    spotify_search_parser.add_argument("query", nargs="+", help="Search query")
    spotify_search_parser.add_argument("--limit", type=int, default=10, help="Number of results")
    spotify_search_parser.set_defaults(func=spotify_search)

    # spotify like
    spotify_like_parser = spotify_subparsers.add_parser("like", help="Like a song")
    spotify_like_parser.add_argument("query", nargs="+", help="Search query to find song")
    spotify_like_parser.set_defaults(func=spotify_like)

    # spotify playlists
    spotify_playlists_parser = spotify_subparsers.add_parser("playlists", help="List playlists")
    spotify_playlists_parser.set_defaults(func=spotify_playlists)

    # -------------------------------------------------------------------------
    # YouTube Music subcommands
    # -------------------------------------------------------------------------
    youtube_parser = subparsers.add_parser("youtube", help="YouTube Music commands")
    youtube_subparsers = youtube_parser.add_subparsers(dest="command")

    # youtube auth
    youtube_auth_parser = youtube_subparsers.add_parser("auth", help="Authenticate with YouTube Music (OAuth)")
    youtube_auth_parser.set_defaults(func=youtube_auth)

    # youtube auth-browser
    youtube_auth_browser_parser = youtube_subparsers.add_parser("auth-browser", help="Authenticate with browser (more reliable)")
    youtube_auth_browser_parser.set_defaults(func=youtube_auth_browser)

    # youtube liked
    youtube_liked_parser = youtube_subparsers.add_parser("liked", help="List liked songs")
    youtube_liked_parser.add_argument("--limit", type=int, default=10, help="Number of songs to fetch")
    youtube_liked_parser.set_defaults(func=youtube_liked)

    # youtube search
    youtube_search_parser = youtube_subparsers.add_parser("search", help="Search for songs")
    youtube_search_parser.add_argument("query", nargs="+", help="Search query")
    youtube_search_parser.add_argument("--limit", type=int, default=10, help="Number of results")
    youtube_search_parser.set_defaults(func=youtube_search)

    # youtube like
    youtube_like_parser = youtube_subparsers.add_parser("like", help="Like a song")
    youtube_like_parser.add_argument("query", nargs="+", help="Search query to find song")
    youtube_like_parser.set_defaults(func=youtube_like)

    # youtube playlists
    youtube_playlists_parser = youtube_subparsers.add_parser("playlists", help="List playlists")
    youtube_playlists_parser.set_defaults(func=youtube_playlists)

    # -------------------------------------------------------------------------
    # Sync subcommands
    # -------------------------------------------------------------------------
    sync_parser = subparsers.add_parser("sync", help="Sync between services")
    sync_subparsers = sync_parser.add_subparsers(dest="command")

    # sync preview
    sync_preview_parser = sync_subparsers.add_parser("preview", help="Preview sync (dry run)")
    sync_preview_parser.add_argument("source", choices=["spotify", "youtube"], help="Source service")
    sync_preview_parser.add_argument("target", choices=["spotify", "youtube"], help="Target service")
    sync_preview_parser.add_argument("--limit", type=int, default=None, help="Limit songs to check")
    sync_preview_parser.add_argument("--min-confidence", type=float, default=0.7, help="Min match confidence (0.0-1.0)")
    sync_preview_parser.set_defaults(func=sync_preview)

    # sync run
    sync_run_parser = sync_subparsers.add_parser("run", help="Run sync operation")
    sync_run_parser.add_argument("source", choices=["spotify", "youtube"], help="Source service")
    sync_run_parser.add_argument("target", choices=["spotify", "youtube"], help="Target service")
    sync_run_parser.add_argument("--limit", type=int, default=None, help="Limit songs to sync")
    sync_run_parser.add_argument("--min-confidence", type=float, default=0.7, help="Min match confidence (0.0-1.0)")
    sync_run_parser.add_argument("-y", "--yes", action="store_true", help="Skip confirmation")
    sync_run_parser.set_defaults(func=sync_run)

    # sync diff
    sync_diff_parser = sync_subparsers.add_parser("diff", help="Compare libraries")
    sync_diff_parser.add_argument("source", choices=["spotify", "youtube"], help="First service")
    sync_diff_parser.add_argument("target", choices=["spotify", "youtube"], help="Second service")
    sync_diff_parser.add_argument("--limit", type=int, default=None, help="Limit songs to compare")
    sync_diff_parser.set_defaults(func=sync_diff)

    # -------------------------------------------------------------------------
    # Parse and execute
    # -------------------------------------------------------------------------
    args = parser.parse_args()

    if not args.service:
        parser.print_help()
        sys.exit(1)

    if not hasattr(args, 'command') or not args.command:
        if args.service == "spotify":
            spotify_parser.print_help()
        elif args.service == "youtube":
            youtube_parser.print_help()
        elif args.service == "sync":
            sync_parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()