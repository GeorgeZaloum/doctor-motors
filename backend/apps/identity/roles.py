from shared.roles import STAFF_ROLES, Role

# Roles that work inside one branch: they cannot exist without one.
BRANCH_BOUND_ROLES = frozenset({Role.SALES_AGENT, Role.RENTAL_AGENT, Role.INSPECTOR})
# Roles that always work across every branch.
COMPANY_WIDE_ROLES = frozenset({Role.SYSTEM_ADMIN})
STAFF_ROLE_CHOICES = [(role.value, role.value.replace("_", " ").title()) for role in Role if role in STAFF_ROLES]

__all__ = ["BRANCH_BOUND_ROLES", "COMPANY_WIDE_ROLES", "STAFF_ROLES", "STAFF_ROLE_CHOICES", "Role"]
