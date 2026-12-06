import { readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { PGlite } from "@electric-sql/pglite";
import { vector } from "@electric-sql/pglite/vector";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const MIGRATIONS_DIR = path.join(ROOT, "supabase", "migrations");

const EXPECTED_TABLES = [
  "advocate_directory",
  "audit_logs",
  "billing_events",
  "billing_invoices",
  "case_analyses",
  "case_documents",
  "cases",
  "consent_records",
  "profiles",
  "statute_chunks",
  "statutory_crosswalk",
  "subscriptions",
];

const failures = [];

function pass(message) {
  console.log(`PASS  ${message}`);
}

function fail(message) {
  failures.push(message);
  console.log(`FAIL  ${message}`);
}

const db = new PGlite({ extensions: { vector } });

await db.exec(
  "CREATE SCHEMA IF NOT EXISTS auth;\n" +
    "CREATE TABLE IF NOT EXISTS auth.users (id uuid PRIMARY KEY);\n" +
    "CREATE OR REPLACE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT NULL::uuid $$;",
);

const migrationFiles = (await readdir(MIGRATIONS_DIR))
  .filter((file) => file.endsWith(".sql"))
  .sort();

for (const file of migrationFiles) {
  const sql = await readFile(path.join(MIGRATIONS_DIR, file), "utf8");
  try {
    await db.exec(sql);
    pass(`migration applied: ${file}`);
  } catch (error) {
    fail(`migration failed (${file}): ${String(error.message).split("\n")[0]}`);
  }
}

const tableRows = await db.query(
  "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename",
);
const tables = tableRows.rows.map((row) => row.tablename);

if (tables.length === EXPECTED_TABLES.length) {
  pass(`${tables.length} tables created`);
} else {
  fail(`expected ${EXPECTED_TABLES.length} tables, found ${tables.length}`);
}

for (const table of EXPECTED_TABLES) {
  if (!tables.includes(table)) {
    fail(`missing table: ${table}`);
  }
}

const rlsRows = await db.query(
  "SELECT c.relname FROM pg_class c " +
    "JOIN pg_namespace n ON n.oid = c.relnamespace " +
    "WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relrowsecurity",
);
const rlsTables = rlsRows.rows.map((row) => row.relname);

for (const table of EXPECTED_TABLES) {
  if (rlsTables.includes(table)) {
    pass(`RLS enabled: ${table}`);
  } else {
    fail(`RLS not enabled: ${table}`);
  }
}

const policyRows = await db.query(
  "SELECT tablename, count(*)::int AS count FROM pg_policies " +
    "WHERE schemaname = 'public' GROUP BY tablename",
);
const policyCounts = new Map(
  policyRows.rows.map((row) => [row.tablename, Number(row.count)]),
);

for (const table of EXPECTED_TABLES) {
  const count = policyCounts.get(table) ?? 0;
  if (count > 0) {
    pass(`policy present: ${table} (${count})`);
  } else {
    fail(`no policy on: ${table}`);
  }
}

const indexRows = await db.query(
  "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'",
);
const indexes = new Set(indexRows.rows.map((row) => row.indexname));

for (const index of [
  "idx_statute_embedding",
  "idx_statute_tsv",
  "idx_statute_lookup",
  "idx_crosswalk_old_lookup",
  "idx_crosswalk_new_lookup",
]) {
  if (indexes.has(index)) {
    pass(`index present: ${index}`);
  } else {
    fail(`missing index: ${index}`);
  }
}

const functionRows = await db.query(
  "SELECT proname FROM pg_proc WHERE proname = 'hybrid_statute_search'",
);
if (functionRows.rows.length > 0) {
  pass("function present: hybrid_statute_search");
} else {
  fail("missing function: hybrid_statute_search");
}

const triggerRows = await db.query(
  "SELECT t.tgname FROM pg_trigger t " +
    "JOIN pg_class c ON c.oid = t.tgrelid " +
    "JOIN pg_namespace n ON n.oid = c.relnamespace " +
    "WHERE n.nspname = 'public' AND NOT t.tgisinternal",
);
const triggers = new Set(triggerRows.rows.map((row) => row.tgname));

for (const trigger of [
  "profiles_guard_privileged_columns",
  "advocate_directory_guard_verification",
]) {
  if (triggers.has(trigger)) {
    pass(`trigger present: ${trigger}`);
  } else {
    fail(`missing trigger: ${trigger}`);
  }
}

const citizenId = "11111111-1111-4111-8111-111111111111";
const secondId = "22222222-2222-4222-8222-222222222222";

try {
  await db.query("INSERT INTO auth.users (id) VALUES ($1), ($2)", [
    citizenId,
    secondId,
  ]);
  await db.query(
    "INSERT INTO public.profiles (id, full_name) VALUES ($1, $2), ($3, $4)",
    [citizenId, "Test Citizen", secondId, "Second Citizen"],
  );
  pass("citizen profile insert allowed");
} catch (error) {
  fail(`citizen profile insert failed: ${String(error.message).split("\n")[0]}`);
}

try {
  await db.query(
    "UPDATE public.profiles SET role = 'advocate' WHERE id = $1",
    [citizenId],
  );
  fail("profile role escalation was allowed");
} catch {
  pass("profile role escalation blocked");
}

try {
  await db.query(
    "INSERT INTO public.profiles (id, full_name, role) VALUES ($1, $2, 'police_io')",
    ["33333333-3333-4333-8333-333333333333", "Escalation Attempt"],
  );
  fail("police role self-assignment was allowed");
} catch {
  pass("police role self-assignment blocked");
}

const advocateInsert = (verified, listed, enrolment) =>
  db.query(
    "INSERT INTO public.advocate_directory (" +
      "user_id, full_name, bar_council_state, enrolment_number, enrolment_year, " +
      "qualifications, practice_areas, courts_practised, languages_spoken, " +
      "office_city, office_state, office_address, contact_email, " +
      "is_verified, is_listed) VALUES (" +
      "$1, $2, $3, $4, $5, $6, ARRAY[$7], ARRAY[$8], ARRAY[$9], " +
      "$10, $11, $12, $13, $14, $15)",
    [
      citizenId,
      "Test Advocate",
      "Karnataka State Bar Council",
      enrolment,
      2015,
      "B.A. LL.B.",
      "Criminal",
      "High Court of Karnataka",
      "English",
      "Bengaluru",
      "Karnataka",
      "Bengaluru",
      "advocate@example.in",
      verified,
      listed,
    ],
  );

try {
  await advocateInsert(true, true, "KAR/1234/2015");
  fail("advocate self-verification was allowed");
} catch {
  pass("advocate self-verification blocked");
}

try {
  await advocateInsert(false, true, "KAR/5678/2015");
  pass("unverified advocate listing insert allowed");
} catch (error) {
  fail(`unverified advocate insert failed: ${String(error.message).split("\n")[0]}`);
}

try {
  await db.query(
    "UPDATE public.advocate_directory SET is_verified = true WHERE user_id = $1",
    [citizenId],
  );
  fail("advocate verification update was allowed");
} catch {
  pass("advocate verification update blocked");
}

await db.close();

console.log();
if (failures.length > 0) {
  console.log(`SCHEMA VERIFICATION: FAILED (${failures.length} issue(s))`);
  process.exit(1);
}

console.log("SCHEMA VERIFICATION: PASSED");
