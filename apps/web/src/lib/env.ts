import { z } from "zod";

const publicEnvSchema = z.object({
  NEXT_PUBLIC_SUPABASE_URL: z.string().url(),
  NEXT_PUBLIC_SUPABASE_ANON_KEY: z.string().min(20),
});

export type PublicEnv = z.infer<typeof publicEnvSchema>;

let cachedPublicEnv: PublicEnv | null = null;

/**
 * Reads and validates the browser-safe environment.
 *
 * Only NEXT_PUBLIC_* values are allowed here. The Supabase service role key is
 * backend-only and must never be imported into any client or shared module.
 */
export function getPublicEnv(): PublicEnv {
  if (cachedPublicEnv) {
    return cachedPublicEnv;
  }

  const parsed = publicEnvSchema.safeParse({
    NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
    NEXT_PUBLIC_SUPABASE_ANON_KEY: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY,
  });

  if (!parsed.success) {
    const missing = parsed.error.issues
      .map((issue) => issue.path.join("."))
      .filter((key, index, keys) => keys.indexOf(key) === index)
      .join(", ");
    throw new Error(
      `Missing or invalid public environment variables: ${missing}. Copy .env.example to .env and set them.`,
    );
  }

  cachedPublicEnv = parsed.data;
  return cachedPublicEnv;
}
