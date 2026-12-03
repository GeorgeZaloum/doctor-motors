from shared.permissions import roles
from shared.roles import STAFF_ROLES, Role

IsStaff = roles(*STAFF_ROLES)
ManagesFleet = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER)
Inspects = roles(Role.INSPECTOR, Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER)
SeesStockReports = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.ACCOUNTANT)
