-- Phase 1: hybrid statute retrieval.
--
-- Reciprocal Rank Fusion (RRF) combines lexical full-text rank and dense
-- vector rank. An exact-section boost ensures a cited section is not lost
-- when the natural-language part of the query dominates the ranking.
--
-- The function is read-only, parameterised, and SECURITY INVOKER so caller
-- RLS still applies. search_path is pinned to prevent shadowing.
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_crosswalk_old_lookup
  ON public.statutory_crosswalk (old_act_code, old_section);

CREATE INDEX IF NOT EXISTS idx_crosswalk_new_lookup
  ON public.statutory_crosswalk (new_act_code, new_section);

CREATE OR REPLACE FUNCTION public.hybrid_statute_search(
  query_text TEXT,
  query_embedding VECTOR(1536),
  match_count INTEGER DEFAULT 10,
  filter_law_packs TEXT[] DEFAULT NULL
)
RETURNS TABLE (
  id BIGINT,
  law_pack TEXT,
  act_code TEXT,
  act_name TEXT,
  section_number TEXT,
  heading TEXT,
  content TEXT,
  status public.statute_status,
  metadata JSONB,
  score DOUBLE PRECISION,
  fts_rank INTEGER,
  vector_rank INTEGER,
  exact_match BOOLEAN
)
LANGUAGE sql
STABLE
SET search_path = public, pg_temp
AS $$
  WITH input AS (
    SELECT
      websearch_to_tsquery(
        'english',
        regexp_replace(COALESCE(query_text, ''), '\s+', ' OR ', 'g')
      ) AS tsq,
      COALESCE(
        ARRAY(
          SELECT DISTINCT lower(m[1])
          FROM regexp_matches(
            COALESCE(query_text, ''),
            '(?:section|article|ipc|crpc|iea|bns|bnss|bsa)\s*[#.:-]?\s*([0-9]{1,4}[a-z]?)',
            'gi'
          ) AS m
        ),
        ARRAY[]::text[]
      ) AS exact_ids
  ),
  fts AS (
    SELECT s.id, ts_rank_cd(s.content_tsv, i.tsq) AS rank
    FROM public.statute_chunks s
    CROSS JOIN input i
    WHERE s.content_tsv @@ i.tsq
      AND (filter_law_packs IS NULL OR s.law_pack = ANY(filter_law_packs))
    ORDER BY rank DESC
    LIMIT 50
  ),
  vec AS (
    SELECT s.id, 1 - (s.embedding <=> query_embedding) AS similarity
    FROM public.statute_chunks s
    WHERE (filter_law_packs IS NULL OR s.law_pack = ANY(filter_law_packs))
    ORDER BY s.embedding <=> query_embedding
    LIMIT 50
  ),
  fts_ranked AS (
    SELECT id, row_number() OVER (ORDER BY rank DESC, id) AS rank_pos
    FROM fts
  ),
  vec_ranked AS (
    SELECT id, row_number() OVER (ORDER BY similarity DESC, id) AS rank_pos
    FROM vec
  ),
  scored AS (
    SELECT
      s.id,
      COALESCE(1.0 / (60 + f.rank_pos), 0)
        + COALESCE(1.0 / (60 + v.rank_pos), 0)
        + CASE WHEN s.section_number = ANY(i.exact_ids) THEN 0.5 ELSE 0 END AS score,
      COALESCE(f.rank_pos, 0) AS fts_rank,
      COALESCE(v.rank_pos, 0) AS vector_rank,
      (s.section_number = ANY(i.exact_ids)) AS exact_match
    FROM public.statute_chunks s
    CROSS JOIN input i
    LEFT JOIN fts_ranked f ON f.id = s.id
    LEFT JOIN vec_ranked v ON v.id = s.id
    WHERE f.id IS NOT NULL OR v.id IS NOT NULL
  )
  SELECT
    s.id,
    s.law_pack,
    s.act_code,
    s.act_name,
    s.section_number,
    s.heading,
    s.content,
    s.status,
    s.metadata,
    sc.score,
    sc.fts_rank::INTEGER,
    sc.vector_rank::INTEGER,
    sc.exact_match
  FROM scored sc
  JOIN public.statute_chunks s ON s.id = sc.id
  ORDER BY sc.score DESC, s.act_code, s.section_number
  LIMIT LEAST(GREATEST(COALESCE(match_count, 10), 1), 50);
$$;
