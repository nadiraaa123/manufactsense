import { describe, expect, it } from "vitest";

import { loginSchema, registerSchema } from "@/features/auth/schemas";
import { whatIfSchema } from "@/features/maintenance/schemas";
import { tariffSchema } from "@/features/settings/schemas";

const valid = { product_type: "M", air_temperature_k: 300, process_temperature_k: 310, rotational_speed_rpm: 1500, torque_nm: 40, tool_wear_min: 100 } as const;

describe("auth schemas", () => {
  it("validates login email", () => {
    expect(loginSchema.safeParse({ email: "nope", password: "x" }).success).toBe(false);
    expect(loginSchema.safeParse({ email: "a@b.co", password: "x" }).success).toBe(true);
  });
  it("requires a password with letters and digits", () => {
    const r = registerSchema.safeParse({ fullName: "Al", email: "a@b.co", password: "abcdefgh" });
    expect(r.success).toBe(false);
    expect(registerSchema.safeParse({ fullName: "Al Ex", email: "a@b.co", password: "abcdefg1" }).success).toBe(true);
  });
});

describe("what-if schema", () => {
  it("accepts typical conditions", () => {
    expect(whatIfSchema.safeParse(valid).success).toBe(true);
  });
  it("enforces backend bounds", () => {
    const r = whatIfSchema.safeParse({ ...valid, torque_nm: 151 });
    expect(r.success).toBe(false);
    expect(r.error?.issues[0].path).toEqual(["torque_nm"]);
  });
  it("rejects NaN from an empty number input", () => {
    expect(whatIfSchema.safeParse({ ...valid, tool_wear_min: Number.NaN }).success).toBe(false);
  });
  it("requires process temperature above air temperature", () => {
    const r = whatIfSchema.safeParse({ ...valid, process_temperature_k: 299 });
    expect(r.success).toBe(false);
    expect(r.error?.issues[0].path).toEqual(["process_temperature_k"]);
  });
  it("requires whole numbers for rpm", () => {
    expect(whatIfSchema.safeParse({ ...valid, rotational_speed_rpm: 1500.5 }).success).toBe(false);
  });
});

describe("tariff schema", () => {
  it("validates price and ISO currency", () => {
    expect(tariffSchema.safeParse({ electricity_price_per_kwh: 0.15, currency: "USD" }).success).toBe(true);
    expect(tariffSchema.safeParse({ electricity_price_per_kwh: 0, currency: "USD" }).success).toBe(false);
    expect(tariffSchema.safeParse({ electricity_price_per_kwh: 0.12345, currency: "USD" }).success).toBe(false);
    expect(tariffSchema.safeParse({ electricity_price_per_kwh: 0.15, currency: "usd" }).success).toBe(false);
  });
});
