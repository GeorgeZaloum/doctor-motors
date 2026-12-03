"""The names of the roles a token can carry - the authorization vocabulary every module's HTTP layer checks.

Only names live here. Who holds a role is decided by `identity`; what a role may do is decided by each
module's own rest/permissions.py and services.
"""
from enum import StrEnum


class Role(StrEnum):
    SYSTEM_ADMIN = "system_admin"
    SALES_MANAGER = "sales_manager"
    RENTAL_MANAGER = "rental_manager"
    ACCOUNTANT = "accountant"
    SALES_AGENT = "sales_agent"
    RENTAL_AGENT = "rental_agent"
    INSPECTOR = "inspector"
    CUSTOMER = "customer"  # not stored: anyone signed in without a staff role


STAFF_ROLES = frozenset(role for role in Role if role is not Role.CUSTOMER)
