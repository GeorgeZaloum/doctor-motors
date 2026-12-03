/**
 * The vehicle form (add and edit): every spec the backend accepts, grouped the way a salesperson reads a car.
 * Built on the server with translated labels and loaded choices; the client only renders it.
 */
import type { LooseT } from "./page";
import type { Choice, FieldSpec, GroupedChoice } from "./form";
import type { Vocab } from "./vocab";

export interface VehicleRecord {
  id: number;
  usage: string;
  branch_id: number;
  make: { id: number; name_ar: string; name_en: string };
  model: { id: number; name_ar: string; name_en: string };
  vin: string;
  plate_number: string;
  trim: string;
  year: number;
  body_type: string;
  condition: string;
  regional_spec: string;
  fuel_type: string;
  transmission: string;
  gears: number | null;
  drivetrain: string;
  engine_capacity_cc: number | null;
  cylinders: number | null;
  horsepower: number | null;
  torque_nm: number | null;
  battery_kwh: string | null;
  electric_range_km: number | null;
  fuel_consumption_l_100km: string | null;
  energy_consumption_kwh_100km: string | null;
  top_speed_kmh: number | null;
  acceleration_0_100_s: string | null;
  doors: number | null;
  seats: number | null;
  exterior_color: string;
  exterior_color_hex: string;
  interior_color: string;
  interior_material: string;
  mileage_km: number;
  previous_owners: number | null;
  accident_history: string;
  paint_condition: string;
  service_history: boolean;
  warranty_until: string | null;
  warranty_km: number | null;
  list_price: string | null;
  floor_price: string | null;
  cost_price: string | null;
  description_ar: string;
  description_en: string;
  is_featured: boolean;
  source: string;
  acquired_on: string | null;
  /** Feature codes on write; the detail read returns the full feature objects. */
  features: (string | { code: string; name_ar: string; name_en: string })[];
  status: string;
  stock_number: string;
  cover_photo: string | null;
  photos: { id: number; url: string; position: number; is_cover: boolean; caption: string }[];
  doctor_score: number | null;
  doctor_grade: string | null;
  listed_at: string | null;
  sold_at: string | null;
  created_at: string;
}

export const featureCodes = (car?: Pick<VehicleRecord, "features">) => (car?.features ?? []).map((f) => (typeof f === "string" ? f : f.code));

const str = (value: unknown) => (value == null ? "" : String(value));

export function vehicleFields({
  t,
  vocab,
  makes,
  models,
  branches,
  features,
  car,
}: {
  t: LooseT;
  vocab: Vocab;
  makes: Choice[];
  models: GroupedChoice[];
  branches: Choice[];
  features: Choice[];
  car?: VehicleRecord;
}): FieldSpec[] {
  const l = (key: string) => t(`car.f.${key}`);
  const editing = !!car;
  const fields: FieldSpec[] = [];
  if (!editing) {
    fields.push(
      { name: "usage", label: l("usage"), kind: "select", required: true, options: vocab.choices("usages"), value: "sale" },
      { name: "branch_id", label: l("branch"), kind: "select", required: true, options: branches, integer: true },
      { name: "make_id", label: l("make"), kind: "select", required: true, options: makes, integer: true },
      { name: "model_id", label: l("model"), kind: "select", required: true, options: models, dependsOn: "make_id", integer: true },
      { name: "vin", label: l("vin"), kind: "text", required: true, help: l("vinHelp") },
    );
  } else {
    fields.push({
      name: "model_id",
      label: l("model"),
      kind: "select",
      options: models.filter((m) => m.group === String(car.make.id)),
      value: String(car.model.id),
      integer: true,
    });
  }
  const v = (key: keyof VehicleRecord) => (car ? str(car[key]) : "");
  fields.push(
    { name: "year", label: l("year"), kind: "number", required: !editing, min: 1980, max: 2030, value: v("year") },
    { name: "trim", label: l("trim"), kind: "text", value: v("trim") },
    { name: "plate_number", label: l("plate"), kind: "text", value: v("plate_number") },
    { name: "body_type", label: l("body"), kind: "select", required: !editing, options: vocab.choices("body_types"), value: v("body_type") },
    { name: "condition", label: l("condition"), kind: "select", required: !editing, options: vocab.choices("conditions"), value: v("condition") },
    { name: "fuel_type", label: l("fuel"), kind: "select", required: !editing, options: vocab.choices("fuel_types"), value: v("fuel_type") },
    { name: "transmission", label: l("transmission"), kind: "select", required: !editing, options: vocab.choices("transmissions"), value: v("transmission") },
    { name: "drivetrain", label: l("drivetrain"), kind: "select", required: !editing, options: vocab.choices("drivetrains"), value: v("drivetrain") },
    { name: "regional_spec", label: l("regional"), kind: "select", options: vocab.choices("regional_specs"), value: v("regional_spec") },
    { name: "gears", label: l("gears"), kind: "number", value: v("gears") },
    { name: "engine_capacity_cc", label: l("engine"), kind: "number", value: v("engine_capacity_cc"), help: l("engineHelp") },
    { name: "cylinders", label: l("cylinders"), kind: "number", value: v("cylinders") },
    { name: "horsepower", label: l("horsepower"), kind: "number", value: v("horsepower") },
    { name: "torque_nm", label: l("torque"), kind: "number", value: v("torque_nm") },
    { name: "battery_kwh", label: l("battery"), kind: "money", value: v("battery_kwh"), help: l("evHelp") },
    { name: "electric_range_km", label: l("range"), kind: "number", value: v("electric_range_km") },
    { name: "fuel_consumption_l_100km", label: l("consumption"), kind: "money", value: v("fuel_consumption_l_100km") },
    { name: "energy_consumption_kwh_100km", label: l("energy"), kind: "money", value: v("energy_consumption_kwh_100km") },
    { name: "top_speed_kmh", label: l("topSpeed"), kind: "number", value: v("top_speed_kmh") },
    { name: "acceleration_0_100_s", label: l("acceleration"), kind: "money", value: v("acceleration_0_100_s") },
    { name: "doors", label: l("doors"), kind: "number", value: v("doors") },
    { name: "seats", label: l("seats"), kind: "number", value: v("seats") },
    { name: "exterior_color", label: l("color"), kind: "text", required: !editing, value: v("exterior_color") },
    { name: "interior_color", label: l("interiorColor"), kind: "text", value: v("interior_color") },
    { name: "interior_material", label: l("interiorMaterial"), kind: "select", options: vocab.choices("interior_materials"), value: v("interior_material") },
    { name: "mileage_km", label: l("mileage"), kind: "number", value: v("mileage_km") },
    { name: "previous_owners", label: l("owners"), kind: "number", value: v("previous_owners") },
    { name: "accident_history", label: l("accidents"), kind: "select", options: vocab.choices("accident_history"), value: v("accident_history") },
    { name: "paint_condition", label: l("paint"), kind: "select", options: vocab.choices("paint_condition"), value: v("paint_condition") },
    { name: "warranty_until", label: l("warrantyUntil"), kind: "date", value: v("warranty_until") },
    { name: "warranty_km", label: l("warrantyKm"), kind: "number", value: v("warranty_km") },
    { name: "list_price", label: l("listPrice"), kind: "money", value: v("list_price") },
    { name: "floor_price", label: l("floorPrice"), kind: "money", value: v("floor_price"), help: l("floorHelp") },
    { name: "cost_price", label: l("costPrice"), kind: "money", value: v("cost_price") },
    { name: "source", label: l("source"), kind: "select", options: vocab.choices("sources"), value: v("source") },
    { name: "acquired_on", label: l("acquiredOn"), kind: "date", value: v("acquired_on") },
    { name: "description_ar", label: l("descriptionAr"), kind: "textarea", value: v("description_ar") },
    { name: "description_en", label: l("descriptionEn"), kind: "textarea", value: v("description_en") },
    { name: "features", label: l("features"), kind: "multi", options: features, value: featureCodes(car) },
    { name: "service_history", label: l("serviceHistory"), kind: "checkbox", value: car?.service_history ?? false, help: l("serviceHistory") },
    { name: "is_featured", label: l("featured"), kind: "checkbox", value: car?.is_featured ?? false, help: l("featuredHelp") },
  );
  return fields;
}
