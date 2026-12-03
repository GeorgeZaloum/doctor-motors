from ..services import trail


def record_staff_action(*, user_id: int, role: str, branch_id: int | None, method: str, path: str,
                        status_code: int, ip_address: str | None) -> None:
    """Called by the composition root's middleware after a staff write request."""
    trail.record(user_id=user_id, role=role, branch_id=branch_id, method=method, path=path,
                 status_code=status_code, ip_address=ip_address)
