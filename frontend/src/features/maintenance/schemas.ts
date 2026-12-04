import { z } from "zod";

const num = (label: string, min: number, max: number) =>
  z.number({ error: `${label} is required` }).min(min, `${label} must be at least ${min}`).max(max, `${label} must be at most ${max}`);

/** Mirrors backend PredictRequest bounds. Process temperature must exceed air temperature (heat flows outwards). */
export const whatIfSchema = z
  .object({
    product_type: z.enum(["L", "M", "H"]),
    air_temperature_k: num("Air temperature", 250, 350),
    process_temperature_k: num("Process temperature", 250, 360),
    rotational_speed_rpm: num("Rotational speed", 500, 4000).int("Use a whole number"),
    torque_nm: num("Torque", 0, 150),
    tool_wear_min: num("Tool wear", 0, 400).int("Use a whole number"),
  })
  .refine((v) => v.process_temperature_k > v.air_temperature_k, {
    path: ["process_temperature_k"],
    message: "Process temperature should be above air temperature",
  });

export type WhatIfValues = z.infer<typeof whatIfSchema>;
