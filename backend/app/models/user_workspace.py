"""Per-user workspace and wallet persistence model for multi-user isolation."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from ..db import db, safe_json_dumps, safe_json_loads, safe_serialize


class UserWorkspace(db.Model):
    """Stores isolated per-user profile, trading wallet balance, and stock buckets."""

    __tablename__ = "user_workspaces"

    uid = db.Column(db.String(128), primary_key=True)
    email = db.Column(db.String(255), nullable=True, index=True)
    name = db.Column(db.String(255), nullable=True)
    photo_url = db.Column(db.String(512), nullable=True)
    email_verified = db.Column(db.Boolean, default=False, nullable=False)
    sign_in_provider = db.Column(db.String(64), nullable=True)
    wallet_balance = db.Column(db.Float, default=100000.0, nullable=False)
    buckets_json = db.Column(db.Text, nullable=True)
    active_portfolio_id = db.Column(db.String(64), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def get_buckets(self) -> List[Dict[str, Any]]:
        """Return user-created stock buckets (empty until the user creates one)."""
        if self.buckets_json is None:
            return []
        parsed = safe_json_loads(self.buckets_json, [])
        return parsed if isinstance(parsed, list) else []

    def set_buckets(self, buckets: List[Dict[str, Any]]) -> None:
        """Persist stock buckets list as JSON."""
        self.buckets_json = safe_json_dumps(buckets)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize workspace state for API responses."""
        return {
            "uid": self.uid,
            "email": self.email,
            "name": self.name,
            "photo_url": self.photo_url,
            "email_verified": bool(self.email_verified),
            "sign_in_provider": self.sign_in_provider,
            "wallet_balance": round(float(self.wallet_balance), 2),
            "buckets": self.get_buckets(),
            "active_portfolio_id": self.active_portfolio_id,
            "created_at": safe_serialize(self.created_at),
            "updated_at": safe_serialize(self.updated_at),
        }
