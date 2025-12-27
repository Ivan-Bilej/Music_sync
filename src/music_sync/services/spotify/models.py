import time
from dataclasses import dataclass


@dataclass
class TokenData:
    """
    Stores OAuth token data with expiration tracking.

    Attributes:
        access_token: The token used for API requests
        refresh_token: Token used to get new access tokens
        expires_at: Unix timestamp when access_token expires
        scope: Space-separated list of granted scopes
        token_type: Token type (always "Bearer" for Spotify)
    """
    access_token: str
    refresh_token: str
    expires_at: float
    scope: str = ""
    token_type: str = "Bearer"

    @property
    def is_expired(self) -> bool:
        """Check if token is expired (with 60 second buffer)."""
        return time.time() >= (self.expires_at - 60)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at,
            "scope": self.scope,
            "token_type": self.token_type,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TokenData":
        """Create TokenData from dictionary."""
        return cls(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            expires_at=data["expires_at"],
            scope=data.get("scope", ""),
            token_type=data.get("token_type", "Bearer"),
        )