import os


def get_current_user_id() -> str:
    """Single auth abstraction point for future Google login."""
    return os.getenv("DEFAULT_USER_ID", "demo-user-001")
