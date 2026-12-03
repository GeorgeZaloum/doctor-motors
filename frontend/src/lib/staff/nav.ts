/**
 * The staff workspace: its sections and who may open each one. The role sets mirror the backend's permission
 * classes (each module's rest/permissions.py / rest/views.py), so a section a role cannot use is never shown.
 * Display only: the API checks every request (and scopes branch staff to their own branch).
 */
import type { Role } from "@/lib/auth/claims";

type StaffRole = Exclude<Role, "customer">;

const ALL: StaffRole[] = ["system_admin", "sales_manager", "rental_manager", "accountant", "sales_agent", "rental_agent", "inspector"];
const SALES_TEAM: StaffRole[] = ["system_admin", "sales_manager", "sales_agent"];
const SALES_MANAGERS: StaffRole[] = ["system_admin", "sales_manager"];
const RENTAL_TEAM: StaffRole[] = ["system_admin", "rental_manager", "rental_agent"];
const RENTAL_MANAGERS: StaffRole[] = ["system_admin", "rental_manager"];
const FLEET_MANAGERS: StaffRole[] = ["system_admin", "sales_manager", "rental_manager"];
const INSPECTS: StaffRole[] = ["system_admin", "sales_manager", "rental_manager", "inspector"];
const SEES_BILLING: StaffRole[] = ["system_admin", "accountant", "sales_manager", "rental_manager"];
const HANDLES_MONEY: StaffRole[] = ["system_admin", "accountant"];
const SEES_CUSTOMERS: StaffRole[] = ["system_admin", "sales_manager", "rental_manager", "accountant", "sales_agent", "rental_agent"];
const ADMIN: StaffRole[] = ["system_admin"];

/** Fine-grained abilities pages use to show or hide a button (same sets as the backend). */
export const CAN = {
  manageFleet: FLEET_MANAGERS,
  inspect: INSPECTS,
  salesTeam: SALES_TEAM,
  salesManager: SALES_MANAGERS,
  rentalTeam: RENTAL_TEAM,
  rentalManager: RENTAL_MANAGERS,
  seeBilling: SEES_BILLING,
  handleMoney: HANDLES_MONEY,
  seeCustomers: SEES_CUSTOMERS,
  verifyLicense: ["system_admin", "sales_manager", "rental_manager", "sales_agent", "rental_agent"] as StaffRole[],
  runOffers: FLEET_MANAGERS,
  admin: ADMIN,
} as const;

export const can = (role: Role, ability: keyof typeof CAN) => (CAN[ability] as readonly string[]).includes(role);

export const SECTION_ICONS = [
  "dashboard",
  "cars",
  "inspections",
  "transfers",
  "leads",
  "drives",
  "reservations",
  "deals",
  "buying",
  "bookings",
  "fleet",
  "customers",
  "invoices",
  "payments",
  "finance",
  "promotions",
  "slots",
  "branches",
  "staff",
  "audit",
  "catalog",
] as const;
export type SectionKey = (typeof SECTION_ICONS)[number];

export interface Section {
  key: SectionKey;
  /** URL segment after /staff ("" = the workspace home). */
  segment: string;
  roles: StaffRole[];
}

export interface SectionGroup {
  key: "overview" | "stock" | "sales" | "rentals" | "money" | "company";
  sections: Section[];
}

export const STAFF_NAV: SectionGroup[] = [
  { key: "overview", sections: [{ key: "dashboard", segment: "", roles: ALL }] },
  {
    key: "stock",
    sections: [
      { key: "cars", segment: "cars", roles: ALL },
      { key: "inspections", segment: "inspections", roles: INSPECTS },
      { key: "transfers", segment: "transfers", roles: FLEET_MANAGERS },
    ],
  },
  {
    key: "sales",
    sections: [
      { key: "leads", segment: "leads", roles: SALES_TEAM },
      { key: "drives", segment: "test-drives", roles: SALES_TEAM },
      { key: "reservations", segment: "reservations", roles: SALES_TEAM },
      { key: "deals", segment: "deals", roles: SALES_TEAM },
      { key: "buying", segment: "buying", roles: SALES_TEAM },
    ],
  },
  {
    key: "rentals",
    sections: [
      { key: "bookings", segment: "bookings", roles: RENTAL_TEAM },
      { key: "fleet", segment: "fleet", roles: RENTAL_MANAGERS },
    ],
  },
  {
    key: "money",
    sections: [
      { key: "customers", segment: "customers", roles: SEES_CUSTOMERS },
      { key: "invoices", segment: "invoices", roles: SEES_BILLING },
      { key: "payments", segment: "payments", roles: SEES_BILLING },
      { key: "finance", segment: "finance", roles: HANDLES_MONEY },
    ],
  },
  {
    key: "company",
    sections: [
      { key: "promotions", segment: "promotions", roles: FLEET_MANAGERS },
      { key: "slots", segment: "home-offers", roles: FLEET_MANAGERS },
      { key: "branches", segment: "branches", roles: ADMIN },
      { key: "staff", segment: "staff", roles: ADMIN },
      { key: "catalog", segment: "catalog", roles: FLEET_MANAGERS },
      { key: "audit", segment: "audit", roles: ADMIN },
    ],
  },
];

export const ALL_SECTIONS = STAFF_NAV.flatMap((group) => group.sections);

export const sectionOf = (key: SectionKey) => ALL_SECTIONS.find((section) => section.key === key)!;

export const allowed = (role: Role, key: SectionKey) => (sectionOf(key).roles as readonly string[]).includes(role);

/** The workspace navigation this role sees (empty groups dropped). */
export function navFor(role: Role): SectionGroup[] {
  return STAFF_NAV.map((group) => ({ ...group, sections: group.sections.filter((s) => (s.roles as readonly string[]).includes(role)) })).filter(
    (group) => group.sections.length > 0,
  );
}

export const hrefOf = (section: Section) => (section.segment ? `/staff/${section.segment}` : "/staff");
