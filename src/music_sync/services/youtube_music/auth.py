"""
YouTube Music OAuth authentication wrapper.

This module wraps ytmusicapi's built-in authentication flows, providing a
consistent interface with our Spotify authentication module.

Supports two authentication methods:
1. OAuth (TV/Device flow) - requires Google Cloud credentials
2. Browser auth - extracts headers from browser (more reliable)

Usage:
    # Option 1: OAuth (may have issues with some accounts)
    auth = YouTubeMusicAuth(
        client_id="your_client_id",
        client_secret="your_client_secret"
    )
    auth.authenticate()

    # Option 2: Browser auth (more reliable)
    auth = YouTubeMusicAuth()
    auth.authenticate_browser()

    ytmusic = auth.get_client()
"""

import json
from pathlib import Path

from ytmusicapi import YTMusic, OAuthCredentials
from ytmusicapi.auth.oauth import RefreshingToken

from .exceptions import YouTubeMusicAuthError


class YouTubeMusicAuth:
    """
    Handles YouTube Music authentication via ytmusicapi.

    Supports two methods:
    - OAuth: Uses Google's TV/Limited Input device flow
    - Browser: Extracts auth headers from your browser (more reliable)

    Args:
        client_id: Google Cloud OAuth client ID (optional for browser auth)
        client_secret: Google Cloud OAuth client secret (optional for browser auth)
        token_cache_path: Path to store auth data

    Example:
        # OAuth method
        auth = YouTubeMusicAuth(
            client_id="your_client_id.apps.googleusercontent.com",
            client_secret="your_client_secret"
        )
        auth.authenticate()

        # OR Browser method (more reliable)
        auth = YouTubeMusicAuth()
        auth.authenticate_browser()

        ytmusic = auth.get_client()
    """

    def __init__(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        token_cache_path: str | Path | None = None,
    ):
        self.client_id = client_id
        self.client_secret = client_secret

        # Default token cache location
        if token_cache_path is None:
            token_cache_path = Path.home() / ".music_sync" / "youtube_music_oauth.json"
        self.token_cache_path = Path(token_cache_path)

        # Browser auth uses a different file
        self.browser_cache_path = self.token_cache_path.parent / "youtube_music_browser.json"

        # OAuth credentials for ytmusicapi (if provided)
        self._oauth_credentials: OAuthCredentials | None = None
        if client_id and client_secret:
            self._oauth_credentials = OAuthCredentials(
                client_id=client_id,
                client_secret=client_secret,
            )

        # Cached YTMusic client
        self._client: YTMusic | None = None

        # Track which auth method was used
        self._auth_method: str | None = None

    # =========================================================================
    # Public Properties
    # =========================================================================

    @property
    def is_authenticated(self) -> bool:
        """Check if we have valid cached credentials."""
        # Check browser auth first (more reliable)
        if self.browser_cache_path.exists():
            try:
                with open(self.browser_cache_path, "r") as f:
                    data = json.load(f)
                # Browser auth needs these headers
                if "cookie" in data or "Cookie" in data:
                    self._auth_method = "browser"
                    return True
            except (json.JSONDecodeError, OSError):
                pass

        # Check OAuth
        if self.token_cache_path.exists():
            try:
                with open(self.token_cache_path, "r") as f:
                    token_data = json.load(f)
                required_fields = ["access_token", "refresh_token", "expires_at"]
                if all(field in token_data for field in required_fields):
                    self._auth_method = "oauth"
                    return True
            except (json.JSONDecodeError, OSError):
                pass

        return False

    # =========================================================================
    # OAuth Authentication Flow
    # =========================================================================

    def authenticate(self, open_browser: bool = False) -> None:
        """
        Run the OAuth authentication flow.

        Note: OAuth may have issues with some accounts (400 errors).
        If you experience problems, try authenticate_browser() instead.

        Args:
            open_browser: Whether to automatically open the browser

        Raises:
            YouTubeMusicAuthError: If authentication fails
        """
        if not self._oauth_credentials:
            raise YouTubeMusicAuthError(
                "OAuth requires client_id and client_secret. "
                "Either provide them or use authenticate_browser() instead."
            )

        self.token_cache_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            print("\n" + "=" * 60)
            print("YouTube Music Authorization (OAuth)")
            print("=" * 60)
            print("\nYou will be shown a URL and a code.")
            print("Visit the URL and enter the code to authorize this app.\n")

            token = RefreshingToken.prompt_for_token(
                credentials=self._oauth_credentials,
                open_browser=open_browser,
                to_file=str(self.token_cache_path),
            )

            print("\n✓ Authorization successful!")
            print(f"Token saved to: {self.token_cache_path}\n")

            self._client = None
            self._auth_method = "oauth"

        except Exception as e:
            raise YouTubeMusicAuthError(f"OAuth authentication failed: {e}") from e

    # =========================================================================
    # Browser Authentication Flow (More Reliable)
    # =========================================================================

    def authenticate_browser(self) -> None:
        """
        Run browser-based authentication.

        This method extracts auth headers from your browser session.
        More reliable than OAuth but requires manual header copying.

        Steps:
        1. Open YouTube Music in your browser and log in
        2. Open Developer Tools (F12) → Network tab
        3. Click on any request to music.youtube.com
        4. Copy the request headers when prompted

        Raises:
            YouTubeMusicAuthError: If authentication fails
        """
        self.browser_cache_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            print("\n" + "=" * 60)
            print("YouTube Music Authorization (Browser)")
            print("=" * 60)
            print("\nThis method extracts auth from your browser session.")
            print("\nSteps:")
            print("1. Open https://music.youtube.com in your browser")
            print("2. Make sure you're logged in")
            print("3. Open Developer Tools (F12)")
            print("4. Go to Network tab")
            print("5. Click on any request to music.youtube.com")
            print("6. Find 'Request Headers' and copy them when prompted\n")

            # Use ytmusicapi's setup function
            from ytmusicapi import setup

            headers = setup(filepath=str(self.browser_cache_path))

            print("\n✓ Authorization successful!")
            print(f"Credentials saved to: {self.browser_cache_path}\n")

            self._client = None
            self._auth_method = "browser"

        except Exception as e:
            raise YouTubeMusicAuthError(f"Browser authentication failed: {e}") from e

    def clear_cache(self) -> None:
        """Delete cached tokens, forcing re-authentication."""
        if self.token_cache_path.exists():
            self.token_cache_path.unlink()
        if self.browser_cache_path.exists():
            self.browser_cache_path.unlink()
        self._client = None
        self._auth_method = None

    # =========================================================================
    # Client Access
    # =========================================================================

    def get_client(self) -> YTMusic:
        """
        Get an authenticated YTMusic client.

        Returns:
            Authenticated YTMusic instance ready to make API calls

        Raises:
            YouTubeMusicAuthError: If not authenticated
        """
        if not self.is_authenticated:
            raise YouTubeMusicAuthError(
                "Not authenticated. Call authenticate() or authenticate_browser() first"
            )

        if self._client is not None:
            return self._client

        try:
            if self._auth_method == "browser":
                # Browser auth - just pass the file path
                self._client = YTMusic(auth=str(self.browser_cache_path))
            else:
                # OAuth - need to pass credentials too
                self._client = YTMusic(
                    auth=str(self.token_cache_path),
                    oauth_credentials=self._oauth_credentials,
                )
            return self._client

        except Exception as e:
            raise YouTubeMusicAuthError(
                f"Failed to create YouTube Music client: {e}"
            ) from e

    # =========================================================================
    # Token Management
    # =========================================================================

    def get_token_info(self) -> dict | None:
        """Get information about the current authentication."""
        # Check browser auth
        if self.browser_cache_path.exists():
            try:
                with open(self.browser_cache_path, "r") as f:
                    return {"method": "browser", "data": json.load(f)}
            except (json.JSONDecodeError, OSError):
                pass

        # Check OAuth
        if self.token_cache_path.exists():
            try:
                with open(self.token_cache_path, "r") as f:
                    return {"method": "oauth", "data": json.load(f)}
            except (json.JSONDecodeError, OSError):
                pass

        return None