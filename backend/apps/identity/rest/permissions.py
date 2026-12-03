from shared.permissions import roles
from shared.roles import Role

IsSystemAdmin = roles(Role.SYSTEM_ADMIN)
# Staff who serve customers and may look at their profile and documents (not inspectors).
CanSeeCustomers = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER, Role.ACCOUNTANT,
                        Role.SALES_AGENT, Role.RENTAL_AGENT)
CanVerifyLicense = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER, Role.SALES_AGENT,
                         Role.RENTAL_AGENT)
CanRegisterCustomers = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER, Role.SALES_AGENT,
                             Role.RENTAL_AGENT)
