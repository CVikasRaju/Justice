import { z } from "zod";

const optionalTrimmed = z.preprocess(
  (value) =>
    typeof value === "string" && value.trim() === "" ? undefined : value,
  z.string().optional(),
);

const optionalEmail = z.preprocess(
  (value) =>
    typeof value === "string" && value.trim() === "" ? undefined : value,
  z.string().email().optional(),
);

const publicEnvSchema = z.object({
  NEXT_PUBLIC_SUPABASE_URL: z.string().url(),
  NEXT_PUBLIC_SUPABASE_ANON_KEY: z.string().min(20),
  NEXT_PUBLIC_CONSENT_NOTICE_VERSION: z.string().min(1),
  NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME: optionalTrimmed,
  NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL: optionalEmail,
});

export type PublicEnv = z.infer<typeof publicEnvSchema>;

const serverEnvSchema = z.object({
  AI_ENGINE_BASE_URL: z.string().url(),
});

export type ServerEnv = z.infer<typeof serverEnvSchema>;

let cachedPublicEnv: PublicEnv | null = null;
let cachedServerEnv: ServerEnv | null = null;

function missing(parsed: z.SafeParseError<unknown>): string {
  return parsed.error.issues
    .map((issue) => issue.path.join("."))
    .filter((key, index, keys) => keys.indexOf(key) === index)
    .join(", ");
}

/**
 * Reads and validates the browser-safe environment.
 *
 * Only NEXT_PUBLIC_* values are allowed here. The Supabase service role key and
 * the AI engine URL are backend-only and must never be imported into a client
 * module.
 */
export function getPublicEnv(): PublicEnv {
  if (cachedPublicEnv) {
    return cachedPublicEnv;
  }

  const parsed = publicEnvSchema.safeParse({
    NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
    NEXT_PUBLIC_SUPABASE_ANON_KEY:
      process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ??
      process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
    NEXT_PUBLIC_CONSENT_NOTICE_VERSION:
      process.env.NEXT_PUBLIC_CONSENT_NOTICE_VERSION,
    NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME:
      process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME,
    NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL:
      process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL,
  });

  if (!parsed.success) {
    throw new Error(
      `Missing or invalid public environment variables: ${missing(parsed)}. ` +
        "Copy .env.example to .env and set them.",
    );
  }

  cachedPublicEnv = parsed.data;
  return cachedPublicEnv;
}

/**
 * Reads the server-only environment used by route handlers.
 *
 * `AI_ENGINE_BASE_URL` is never exposed to the browser: the browser only calls
 * the same-origin BFF, which forwards the request with the session token.
 */
export function getServerEnv(): ServerEnv {
  if (cachedServerEnv) {
    return cachedServerEnv;
  }

  const parsed = serverEnvSchema.safeParse({
    AI_ENGINE_BASE_URL: process.env.AI_ENGINE_BASE_URL,
  });

  if (!parsed.success) {
    throw new Error(
      `Missing or invalid server environment variables: ${missing(parsed)}`,
    );
  }

  cachedServerEnv = parsed.data;
  return cachedServerEnv;
}
