import { z } from "zod";

export const tariffSchema = z.object({
  electricity_price_per_kwh: z
    .number({ error: "Enter a price" })
    .gt(0, "Price must be greater than 0")
    .max(10, "Price must be at most 10 per kWh")
    .refine((v) => Math.abs(Math.round(v * 10000) - v * 10000) < 1e-6, "Use at most 4 decimal places"),
  currency: z.string().regex(/^[A-Z]{3}$/, "Use a 3-letter ISO currency code, e.g. USD"),
});
export type TariffValues = z.infer<typeof tariffSchema>;
