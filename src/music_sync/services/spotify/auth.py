"""
Spotify OAuth 2.0 authentication with PKCE extension.

This module handles the complete authentication flow:
1. Generate PKCE code verifier and challenge
2. Open browser for user authorization
3. Capture callback via local HTTP server
4. Exchange authorization code for access token
5. Store and refresh tokens automatically

Usage:
    auth = SpotifyAuth(client_id="your_client_id")
    auth.authenticate()  # Opens browser, waits for user
    token = auth.get_access_token()  # Returns valid token, refreshes if needed
"""

import base64
import hashlib
import json
import secrets
import threading
import time
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlencode, urlparse, parse_qs

import requests

from .constants import SPOTIFY_AUTH_URL, SPOTIFY_TOKEN_URL, DEFAULT_SCOPES, DEFAULT_REDIRECT_URI
from .exceptions import SpotifyAuthError
from .models import TokenData


class SpotifyAuth:
    """
    Handles Spotify OAuth 2.0 authentication with PKCE.

    PKCE (Proof Key for Code Exchange) is the recommended flow for desktop
    and mobile applications where a client secret cannot be safely stored.

    Args:
        client_id: Your Spotify application's client ID
        redirect_uri: URI where Spotify will redirect after authorization
        scopes: List of permission scopes to request
        token_cache_path: Path to store tokens for reuse

    Example:
        auth = SpotifyAuth(client_id="abc123")
        auth.authenticate()

        # Later, get a valid access token
        token = auth.get_access_token()
    """

    def __init__(
        self,
        client_id: str,
        redirect_uri: str = DEFAULT_REDIRECT_URI,
        scopes: list[str] | None = None,
        token_cache_path: str | Path | None = None,
    ):
        self.client_id = client_id
        self.redirect_uri = redirect_uri
        self.scopes = scopes or DEFAULT_SCOPES

        # Default token cache location
        if token_cache_path is None:
            token_cache_path = Path.home() / ".music_sync" / "spotify_token.json"
        self.token_cache_path = Path(token_cache_path)

        # PKCE values (generated fresh for each auth flow)
        self._code_verifier: str | None = None

        # Current token data
        self._token_data: TokenData | None = None

        # Try to load cached token
        self._load_cached_token()

    # =========================================================================
    # PKCE Helpers
    # =========================================================================

    @staticmethod
    def _generate_code_verifier() -> str:
        """
        Generate a cryptographically random code verifier.

        Per PKCE spec, this should be 43-128 characters from [A-Za-z0-9-._~].
        We use 64 bytes of randomness encoded as URL-safe base64.
        """
        return secrets.token_urlsafe(64)[:128]

    @staticmethod
    def _generate_code_challenge(verifier: str) -> str:
        """
        Generate code challenge from verifier using SHA256.

        challenge = BASE64URL(SHA256(verifier))
        """
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")

    # =========================================================================
    # Token Cache Management
    # =========================================================================

    def _load_cached_token(self) -> bool:
        """Load token from cache file. Returns True if successful."""
        if not self.token_cache_path.exists():
            return False

        try:
            with open(self.token_cache_path, "r") as f:
                data = json.load(f)
            self._token_data = TokenData.from_dict(data)
            return True
        except (json.JSONDecodeError, KeyError, OSError):
            # Invalid cache file, will need to re-authenticate
            return False

    def _save_token_to_cache(self) -> None:
        """Save current token to cache file."""
        if self._token_data is None:
            return

        # Create directory if needed
        self.token_cache_path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.token_cache_path, "w") as f:
            json.dump(self._token_data.to_dict(), f, indent=2)

    def clear_cache(self) -> None:
        """Delete cached token, forcing re-authentication."""
        if self.token_cache_path.exists():
            self.token_cache_path.unlink()
        self._token_data = None

    # =========================================================================
    # OAuth Flow
    # =========================================================================

    def get_authorization_url(self) -> tuple[str, str]:
        """
        Generate the Spotify authorization URL.

        Returns:
            Tuple of (authorization_url, code_verifier)
        """
        self._code_verifier = self._generate_code_verifier()
        code_challenge = self._generate_code_challenge(self._code_verifier)

        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(self.scopes),
            "code_challenge_method": "S256",
            "code_challenge": code_challenge,
        }

        url = f"{SPOTIFY_AUTH_URL}?{urlencode(params)}"
        return url, self._code_verifier

    def exchange_code_for_token(self, authorization_code: str) -> TokenData:
        """
        Exchange authorization code for access and refresh tokens.

        Args:
            authorization_code: The code returned by Spotify after user authorization

        Returns:
            TokenData with access token, refresh token, and expiration

        Raises:
            SpotifyAuthError: If token exchange fails
        """
        if self._code_verifier is None:
            raise SpotifyAuthError("No code verifier - did you call get_authorization_url first?")

        data = {
            "grant_type": "authorization_code",
            "code": authorization_code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "code_verifier": self._code_verifier,
        }

        response = requests.post(SPOTIFY_TOKEN_URL, data=data)

        if response.status_code != 200:
            error_data = response.json()
            raise SpotifyAuthError(
                f"Token exchange failed: {error_data.get('error_description', error_data.get('error', 'Unknown error'))}"
            )

        token_response = response.json()

        self._token_data = TokenData(
            access_token=token_response["access_token"],
            refresh_token=token_response["refresh_token"],
            expires_at=time.time() + token_response["expires_in"],
            scope=token_response.get("scope", ""),
            token_type=token_response.get("token_type", "Bearer"),
        )

        self._save_token_to_cache()
        return self._token_data

    def refresh_access_token(self) -> TokenData:
        """
        Refresh the access token using the refresh token.

        Returns:
            Updated TokenData with new access token

        Raises:
            SpotifyAuthError: If refresh fails or no refresh token available
        """
        if self._token_data is None or not self._token_data.refresh_token:
            raise SpotifyAuthError("No refresh token available - need to re-authenticate")

        data = {
            "grant_type": "refresh_token",
            "refresh_token": self._token_data.refresh_token,
            "client_id": self.client_id,
        }

        response = requests.post(SPOTIFY_TOKEN_URL, data=data)

        if response.status_code != 200:
            error_data = response.json()
            raise SpotifyAuthError(
                f"Token refresh failed: {error_data.get('error_description', error_data.get('error', 'Unknown error'))}"
            )

        token_response = response.json()

        # Update token data (refresh_token might not be returned, keep existing)
        self._token_data = TokenData(
            access_token=token_response["access_token"],
            refresh_token=token_response.get("refresh_token", self._token_data.refresh_token),
            expires_at=time.time() + token_response["expires_in"],
            scope=token_response.get("scope", self._token_data.scope),
            token_type=token_response.get("token_type", "Bearer"),
        )

        self._save_token_to_cache()
        return self._token_data

    # =========================================================================
    # Main Authentication Flow
    # =========================================================================

    def authenticate(self, open_browser: bool = True) -> TokenData:
        """
        Run the complete OAuth authentication flow.

        1. Opens browser for user to authorize
        2. Starts local server to capture redirect
        3. Exchanges code for tokens

        Args:
            open_browser: Whether to automatically open the browser

        Returns:
            TokenData with valid access token

        Raises:
            SpotifyAuthError: If authentication fails
        """
        auth_url, _ = self.get_authorization_url()

        # Parse redirect URI to get host and port
        parsed = urlparse(self.redirect_uri)
        host = parsed.hostname or "localhost"
        port = parsed.port or 8888

        # Will store the authorization code from callback
        auth_result: dict = {"code": None, "error": None}

        class CallbackHandler(BaseHTTPRequestHandler):
            """HTTP handler to capture OAuth callback."""

            def do_GET(handler_self):
                """Handle GET request from Spotify redirect."""
                query = parse_qs(urlparse(handler_self.path).query)

                if "code" in query:
                    auth_result["code"] = query["code"][0]
                    handler_self.send_response(200)
                    handler_self.send_header("Content-type", "text/html")
                    handler_self.end_headers()
                    handler_self.wfile.write(b"""
                        <html>
                        <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                            <h1>&#10004; Authentication Successful!</h1>
                            <p>You can close this window and return to the application.</p>
                        </body>
                        </html>
                    """)

                elif "error" in query:
                    auth_result["error"] = query.get("error_description", query["error"])[0]
                    handler_self.send_response(400)
                    handler_self.send_header("Content-type", "text/html")
                    handler_self.end_headers()
                    handler_self.wfile.write(f"""
                        <html>
                        <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                            <h1>&#10008; Authentication Failed</h1>
                            <p>Error: {auth_result["error"]}</p>
                        </body>
                        </html>
                    """.encode())

                else:
                    handler_self.send_response(400)
                    handler_self.end_headers()

            def log_message(handler_self, format, *args):
                """Suppress default logging."""
                pass

        # Start local server in background thread
        server = HTTPServer((host, port), CallbackHandler)
        server_thread = threading.Thread(target=server.handle_request)
        server_thread.start()

        # Open browser for user authorization
        if open_browser:
            print(f"\nOpening browser for Spotify authorization...")
            print(f"If browser doesn't open, visit:\n{auth_url}\n")
            webbrowser.open(auth_url)
        else:
            print(f"\nPlease visit this URL to authorize:\n{auth_url}\n")

        # Wait for callback
        print("Waiting for authorization...")
        server_thread.join(timeout=120)  # 2 minute timeout
        server.server_close()

        if auth_result["error"]:
            raise SpotifyAuthError(f"Authorization denied: {auth_result['error']}")

        if auth_result["code"] is None:
            raise SpotifyAuthError("Authorization timed out - no response received")

        # Exchange code for token
        print("Authorization received! Exchanging for access token...")
        return self.exchange_code_for_token(auth_result["code"])

    # =========================================================================
    # Public API
    # =========================================================================

    @property
    def is_authenticated(self) -> bool:
        """Check if we have valid (or refreshable) tokens."""
        return self._token_data is not None

    def get_access_token(self) -> str:
        """
        Get a valid access token, refreshing if necessary.

        Returns:
            Valid access token string

        Raises:
            SpotifyAuthError: If no token available and can't refresh
        """
        if self._token_data is None:
            raise SpotifyAuthError("Not authenticated - call authenticate() first")

        if self._token_data.is_expired:
            self.refresh_access_token()

        return self._token_data.access_token

    def get_auth_header(self) -> dict[str, str]:
        """
        Get the Authorization header for API requests.

        Returns:
            Dict with Authorization header ready to use with requests

        Example:
            headers = auth.get_auth_header()
            response = requests.get(url, headers=headers)
        """
        return {"Authorization": f"Bearer {self.get_access_token()}"}