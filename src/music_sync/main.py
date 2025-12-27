"""
Allow running music_sync as a module.

Usage:
    python -m music_sync spotify auth
    python -m music_sync youtube liked --limit 10
"""

from music_sync.cli import main

if __name__ == "__main__":
    main()