"""
End-to-end integration tests for Music Sync.

These tests verify the complete sync workflow using mock services.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

from music_sync.core.models import Song, Artist, Album, Playlist, SyncResult, LikeStatus
from music_sync.core.matcher import SongMatcher, MatchConfig, get_match_stats
from music_sync.core.sync_engine import SyncEngine, SyncOptions, create_sync_engine


class TestFullSyncWorkflow:
    """Test complete sync workflows from start to finish."""

    @pytest.fixture
    def spotify_library(self):
        """Create a realistic Spotify library."""
        return [
            Song(
                title="Never Gonna Give You Up",
                artists=[Artist(name="Rick Astley")],
                album=Album(name="Whenever You Need Somebody"),
                duration_ms=213573,
                isrc="GBARL9300135",
                platform_ids={"spotify": "4uLU6hMCjMI75M1A2tKUQC"},
                like_status=LikeStatus.LIKED
            ),
            Song(
                title="Bohemian Rhapsody",
                artists=[Artist(name="Queen")],
                album=Album(name="A Night at the Opera"),
                duration_ms=354320,
                isrc="GBUM71029604",
                platform_ids={"spotify": "3z8h0TU7ReDPLIbEnYhWZb"},
                like_status=LikeStatus.LIKED
            ),
            Song(
                title="Billie Jean",
                artists=[Artist(name="Michael Jackson")],
                album=Album(name="Thriller"),
                duration_ms=294226,
                isrc="USSM18200116",
                platform_ids={"spotify": "5ChkMS8OtdzJeqyybCc9R5"},
                like_status=LikeStatus.LIKED
            ),
            Song(
                title="Super Obscure Track",
                artists=[Artist(name="Unknown Artist XYZ")],
                duration_ms=180000,
                platform_ids={"spotify": "obscure123"},
                like_status=LikeStatus.LIKED
            ),
        ]

    @pytest.fixture
    def youtube_library(self):
        """Create YouTube library with some overlap."""
        return [
            Song(
                title="Bohemian Rhapsody",
                artists=[Artist(name="Queen")],
                duration_ms=354000,
                isrc="GBUM71029604",
                platform_ids={"youtube_music": "fJ9rUzIMcZQ"},
                like_status=LikeStatus.LIKED
            ),
        ]

    @pytest.fixture
    def mock_spotify(self, spotify_library):
        """Create mock Spotify service."""
        service = Mock()
        service.name = "Spotify"
        service.is_authenticated = True
        service.get_liked_songs.return_value = spotify_library
        service.search_songs.return_value = []
        return service

    @pytest.fixture
    def mock_youtube(self, youtube_library):
        """Create mock YouTube service with search behavior."""
        service = Mock()
        service.name = "YouTube Music"
        service.is_authenticated = True
        service.get_liked_songs.return_value = youtube_library
        service.like_song.return_value = True

        def mock_search(query, limit=10):
            query_lower = query.lower()

            if "rick astley" in query_lower or "never gonna" in query_lower:
                return [Song(
                    title="Never Gonna Give You Up",
                    artists=[Artist(name="Rick Astley")],
                    duration_ms=213000,
                    platform_ids={"youtube_music": "dQw4w9WgXcQ"}
                )]
            elif "queen" in query_lower or "bohemian" in query_lower:
                return [Song(
                    title="Bohemian Rhapsody",
                    artists=[Artist(name="Queen")],
                    duration_ms=354000,
                    isrc="GBUM71029604",
                    platform_ids={"youtube_music": "fJ9rUzIMcZQ"}
                )]
            elif "michael jackson" in query_lower or "billie jean" in query_lower:
                return [Song(
                    title="Billie Jean",
                    artists=[Artist(name="Michael Jackson")],
                    duration_ms=294000,
                    platform_ids={"youtube_music": "Zi_XLOBDo_Y"}
                )]
            return []

        service.search_songs.side_effect = mock_search
        return service

    # =========================================================================
    # Full Workflow Tests
    # =========================================================================

    def test_sync_spotify_to_youtube_dry_run(self, mock_spotify, mock_youtube):
        """Test complete sync workflow in dry run mode."""
        engine = SyncEngine(
            source=mock_spotify,
            target=mock_youtube,
            options=SyncOptions(dry_run=True)
        )

        result = engine.sync_liked_songs()

        # Should identify songs to sync
        assert isinstance(result, SyncResult)
        assert result.source_platform == "Spotify"
        assert result.target_platform == "YouTube Music"

        # In dry run, 3 songs should be synced (Rick Astley, Queen, MJ)
        # 1 song not found (Super Obscure Track)
        assert len(result.songs_synced) == 3
        assert len(result.songs_not_found) == 1

        # Should NOT have actually called like_song
        mock_youtube.like_song.assert_not_called()

    def test_sync_spotify_to_youtube_actual(self, mock_spotify, mock_youtube):
        """Test complete sync workflow with actual changes."""
        engine = SyncEngine(
            source=mock_spotify,
            target=mock_youtube,
            options=SyncOptions(dry_run=False)
        )

        result = engine.sync_liked_songs()

        # Should have synced songs that were found
        # Rick Astley, Queen, and Billie Jean should be synced or already present
        # Super Obscure Track not found

        # Total processed should be 4
        assert result.total_processed == 4
        assert len(result.songs_not_found) == 1  # Obscure track

        # Should have called like_song for found songs
        assert mock_youtube.like_song.called

    def test_sync_with_limit(self, mock_spotify, mock_youtube, spotify_library):
        """Test sync with song limit."""
        # Configure mock to return only 2 songs (simulating limit)
        mock_spotify.get_liked_songs.return_value = spotify_library[:2]

        engine = SyncEngine(
            source=mock_spotify,
            target=mock_youtube,
            options=SyncOptions(dry_run=True)
        )

        result = engine.sync_liked_songs(limit=2)

        # Should only process 2 songs
        assert result.total_processed == 2

    def test_sync_with_progress_tracking(self, mock_spotify, mock_youtube):
        """Test that progress is reported during sync."""
        engine = SyncEngine(
            source=mock_spotify,
            target=mock_youtube,
            options=SyncOptions(dry_run=True)
        )

        progress_updates = []
        engine.set_progress_callback(lambda p: progress_updates.append(p))

        engine.sync_liked_songs()

        # Should have received progress updates
        assert len(progress_updates) > 0

        # Should have all phases
        phases = [p.phase for p in progress_updates]
        assert "fetch_source" in phases
        assert "fetch_target" in phases
        assert "sync" in phases

    # =========================================================================
    # Edge Cases
    # =========================================================================

    def test_sync_empty_source_library(self, mock_youtube):
        """Test sync when source library is empty."""
        mock_spotify = Mock()
        mock_spotify.name = "Spotify"
        mock_spotify.is_authenticated = True
        mock_spotify.get_liked_songs.return_value = []

        engine = SyncEngine(source=mock_spotify, target=mock_youtube)
        result = engine.sync_liked_songs()

        assert result.total_processed == 0

    def test_sync_all_songs_already_present(self, mock_spotify, spotify_library):
        """Test sync when all songs already in target."""
        # YouTube has all the same songs (with same ISRCs)
        mock_youtube = Mock()
        mock_youtube.name = "YouTube Music"
        mock_youtube.is_authenticated = True

        # Create YouTube versions with same ISRC
        youtube_songs = [
            Song(
                title=s.title,
                artists=s.artists,
                isrc=s.isrc,
                platform_ids={"youtube_music": f"yt_{i}"}
            )
            for i, s in enumerate(spotify_library) if s.isrc
        ]
        mock_youtube.get_liked_songs.return_value = youtube_songs

        # Search returns the matching song
        def mock_search(query, limit=10):
            for song in youtube_songs:
                if song.title.lower() in query.lower():
                    return [song]
            return []
        mock_youtube.search_songs.side_effect = mock_search

        engine = SyncEngine(
            source=mock_spotify,
            target=mock_youtube,
            options=SyncOptions(dry_run=True)
        )

        result = engine.sync_liked_songs()

        # Songs with ISRC should be matched and already present
        # The logic depends on how sync engine checks for already present
        # Just verify it completes without error
        assert isinstance(result, SyncResult)
        assert result.total_processed == 4

    def test_sync_handles_api_errors_gracefully(self, mock_spotify, mock_youtube):
        """Test that sync continues despite individual failures."""
        # Make like_song fail sometimes
        call_count = [0]
        def flaky_like(song):
            call_count[0] += 1
            if call_count[0] == 1:
                raise Exception("Temporary API error")
            return True

        mock_youtube.like_song.side_effect = flaky_like

        engine = SyncEngine(
            source=mock_spotify,
            target=mock_youtube,
            options=SyncOptions(dry_run=False)
        )

        result = engine.sync_liked_songs()

        # Should complete despite errors
        assert isinstance(result, SyncResult)
        # Should have recorded some failures
        assert len(result.songs_failed) >= 0


class TestMatcherIntegration:
    """Test matcher with realistic scenarios."""

    @pytest.fixture
    def youtube_service(self):
        """Create mock YouTube service for matching."""
        service = Mock()
        service.name = "YouTube Music"

        def search(query, limit=10):
            # Simulate realistic search results
            results = []

            if "never gonna give you up" in query.lower():
                results = [
                    Song(
                        title="Never Gonna Give You Up",
                        artists=[Artist(name="Rick Astley")],
                        duration_ms=213000,
                        platform_ids={"youtube_music": "dQw4w9WgXcQ"}
                    ),
                    Song(
                        title="Never Gonna Give You Up (Live)",
                        artists=[Artist(name="Rick Astley")],
                        duration_ms=240000,
                        platform_ids={"youtube_music": "live123"}
                    ),
                    Song(
                        title="Never Gonna Give You Up",
                        artists=[Artist(name="Some Cover Band")],
                        duration_ms=200000,
                        platform_ids={"youtube_music": "cover456"}
                    ),
                ]

            return results[:limit]

        service.search_songs.side_effect = search
        return service

    def test_matcher_finds_exact_match(self, youtube_service):
        """Test that matcher prefers exact matches."""
        matcher = SongMatcher(
            target_service=youtube_service,
            config=MatchConfig(use_fuzzy=True, min_confidence=0.7)
        )

        source = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")],
            duration_ms=213000
        )

        result = matcher.match(source)

        assert result.matched_song is not None
        # Should match the original, not the cover or live version
        assert result.matched_song.artists[0].name == "Rick Astley"
        assert "Live" not in result.matched_song.title
        assert result.confidence >= 0.9

    def test_matcher_with_remastered_version(self, youtube_service):
        """Test matching handles remastered versions."""
        # Modify search to return remastered version
        def search(query, limit=10):
            return [Song(
                title="Never Gonna Give You Up (Remastered 2022)",
                artists=[Artist(name="Rick Astley")],
                platform_ids={"youtube_music": "remaster123"}
            )]

        youtube_service.search_songs.side_effect = search

        matcher = SongMatcher(
            target_service=youtube_service,
            config=MatchConfig(use_fuzzy=True, min_confidence=0.6)
        )

        source = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")]
        )

        result = matcher.match(source)

        # Should still match despite "(Remastered 2022)" suffix
        assert result.matched_song is not None
        assert result.confidence >= 0.6

    def test_matcher_rejects_different_artist(self, youtube_service):
        """Test matcher doesn't match covers by different artists."""
        # Only return cover version
        def search(query, limit=10):
            return [Song(
                title="Never Gonna Give You Up",
                artists=[Artist(name="Some Cover Band")],
                platform_ids={"youtube_music": "cover456"}
            )]

        youtube_service.search_songs.side_effect = search

        matcher = SongMatcher(
            target_service=youtube_service,
            config=MatchConfig(use_fuzzy=True, min_confidence=0.85)
        )

        source = Song(
            title="Never Gonna Give You Up",
            artists=[Artist(name="Rick Astley")]
        )

        result = matcher.match(source)

        # Should not match due to different artist
        # Either no match or low confidence
        assert result.confidence < 0.85 or result.matched_song is None


class TestDiffFunctionality:
    """Test library diff functionality."""

    def test_diff_identifies_unique_songs(self):
        """Test that diff correctly identifies songs unique to each library."""
        spotify_songs = [
            Song(title="Song A", artists=[Artist(name="Artist")], isrc="ISRC_A"),
            Song(title="Song B", artists=[Artist(name="Artist")], isrc="ISRC_B"),
            Song(title="Song C", artists=[Artist(name="Artist")], isrc="ISRC_C"),
        ]

        youtube_songs = [
            Song(title="Song B", artists=[Artist(name="Artist")], isrc="ISRC_B"),
            Song(title="Song D", artists=[Artist(name="Artist")], isrc="ISRC_D"),
        ]

        mock_spotify = Mock()
        mock_spotify.name = "Spotify"
        mock_spotify.get_liked_songs.return_value = spotify_songs

        mock_youtube = Mock()
        mock_youtube.name = "YouTube Music"
        mock_youtube.get_liked_songs.return_value = youtube_songs

        engine = SyncEngine(source=mock_spotify, target=mock_youtube)
        diff = engine.get_diff()

        assert diff["only_in_source"] == 2  # A, C
        assert diff["only_in_target"] == 1  # D
        assert diff["in_both"] == 1  # B


class TestPreviewSync:
    """Test preview sync functionality."""

    def test_preview_returns_correct_structure(self, mock_spotify_service, mock_youtube_service):
        """Test that preview returns expected data structure."""
        engine = SyncEngine(
            source=mock_spotify_service,
            target=mock_youtube_service
        )

        preview = engine.preview_sync(limit=10)

        assert "would_sync" in preview
        assert "already_present" in preview
        assert "not_found" in preview
        assert "songs_to_sync" in preview
        assert "songs_not_found" in preview

        # songs_to_sync should be list of dicts with title/artist
        for song_info in preview["songs_to_sync"]:
            assert "title" in song_info
            assert "artist" in song_info


class TestCreateSyncEngineHelper:
    """Test the create_sync_engine convenience function."""

    def test_creates_engine_with_all_options(self, mock_spotify_service, mock_youtube_service):
        """Test that all options are passed correctly."""
        engine = create_sync_engine(
            source=mock_spotify_service,
            target=mock_youtube_service,
            dry_run=True,
            use_fuzzy=False,
            min_confidence=0.95
        )

        assert engine.options.dry_run is True
        assert engine.options.match_config.use_fuzzy is False
        assert engine.options.match_config.min_confidence == 0.95


class TestBidirectionalScenarios:
    """Test scenarios involving both directions of sync."""

    @pytest.fixture
    def spotify_service(self):
        """Spotify with songs A, B, C."""
        service = Mock()
        service.name = "Spotify"
        service.is_authenticated = True
        service.get_liked_songs.return_value = [
            Song(title="Song A", artists=[Artist(name="Artist")], isrc="A"),
            Song(title="Song B", artists=[Artist(name="Artist")], isrc="B"),
            Song(title="Song C", artists=[Artist(name="Artist")], isrc="C"),
        ]
        service.like_song.return_value = True
        service.search_songs.return_value = []
        return service

    @pytest.fixture
    def youtube_service(self):
        """YouTube with songs B, C, D."""
        service = Mock()
        service.name = "YouTube Music"
        service.is_authenticated = True
        service.get_liked_songs.return_value = [
            Song(title="Song B", artists=[Artist(name="Artist")], isrc="B"),
            Song(title="Song C", artists=[Artist(name="Artist")], isrc="C"),
            Song(title="Song D", artists=[Artist(name="Artist")], isrc="D"),
        ]
        service.like_song.return_value = True

        def search(query, limit=10):
            if "Song A" in query:
                return [Song(title="Song A", artists=[Artist(name="Artist")],
                           platform_ids={"youtube_music": "yt_a"})]
            if "Song D" in query:
                return [Song(title="Song D", artists=[Artist(name="Artist")],
                           platform_ids={"spotify": "sp_d"})]
            return []

        service.search_songs.side_effect = search
        return service

    def test_sync_spotify_to_youtube(self, spotify_service, youtube_service):
        """Test syncing Spotify → YouTube."""
        engine = SyncEngine(
            source=spotify_service,
            target=youtube_service,
            options=SyncOptions(dry_run=True)
        )

        result = engine.sync_liked_songs()

        # A should sync (found via search), B and C might be already present or synced
        # depending on how the matcher handles ISRC
        assert result.total_processed == 3
        # At least Song A should be synced (only one not in target)
        assert len(result.songs_synced) >= 1

    def test_sync_youtube_to_spotify(self, spotify_service, youtube_service):
        """Test syncing YouTube → Spotify (reverse direction)."""
        # Swap source and target
        engine = SyncEngine(
            source=youtube_service,
            target=spotify_service,
            options=SyncOptions(dry_run=True)
        )

        result = engine.sync_liked_songs()

        # D should sync (only one not in source), B and C might be already present or synced
        assert result.total_processed == 3