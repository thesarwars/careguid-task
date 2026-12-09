import { z } from "zod";

const optionalText = (max: number) => z.string().trim().max(max).transform((v) => v || null);
const amount = z
  .string()
  .trim()
  .refine((v) => v === "" || /^-?\(?[\d\s.,]+\)?$/.test(v), "Enter a number")
  .transform((v) => v || null);

export const correctionSchema = z.object({
  invoice_number: optionalText(128),
  invoice_date: z
    .string()
    .trim()
    .refine((v) => v === "" || /^\d{4}-\d{2}-\d{2}$/.test(v), "Use YYYY-MM-DD")
    .transform((v) => v || null),
  supplier_name: optionalText(255),
  customer_name: optionalText(255),
  subtotal: amount,
  tax: amount,
  total: amount,
  currency: z
    .string()
    .trim()
    .toUpperCase()
    .refine((v) => v === "" || /^[A-Z]{3}$/.test(v), "3-letter ISO code")
    .transform((v) => v || null),
  line_items: z.array(
    z.object({ description: optionalText(2000), quantity: amount, unit_price: amount, amount }),
  ),
  reason: z.string().trim().max(500),
});

export type CorrectionFormValues = z.input<typeof correctionSchema>;
