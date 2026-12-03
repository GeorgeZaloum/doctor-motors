from dataclasses import dataclass


@dataclass(frozen=True)
class UserDTO:
    """Contact details other modules may show or use. Never credentials or security data."""

    id: int
    email: str
    full_name: str
    phone: str
    preferred_language: str
    is_active: bool
