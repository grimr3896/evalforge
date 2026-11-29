CREATE OR REPLACE VIEW public.v_run_summary
WITH (security_invoker = true)
AS
WITH score_per_response AS (
  SELECT response_id, AVG(overall_score) AS avg_score
  FROM public.judge_scores GROUP BY response_id
),
response_per_case AS (
  SELECT mr.evaluation_case_id,
         COUNT(*) FILTER (WHERE mr.status='success') AS successful_responses,
         COUNT(*) FILTER (WHERE mr.status='error') AS failed_responses,
         SUM(mr.estimated_cost_usd) AS estimated_cost_usd,
         AVG(mr.latency_ms) AS avg_latency_ms,
         AVG(s.avg_score) AS avg_judge_score
  FROM public.model_responses mr
  LEFT JOIN score_per_response s ON s.response_id=mr.id
  GROUP BY mr.evaluation_case_id
),
case_per_run AS (
  SELECT c.run_id, COUNT(*) AS case_count,
         SUM(rc.successful_responses) AS successful_responses,
         SUM(rc.failed_responses) AS failed_responses,
         SUM(rc.estimated_cost_usd) AS estimated_cost_usd,
         AVG(rc.avg_latency_ms) AS avg_latency_ms,
         AVG(rc.avg_judge_score) AS avg_judge_score
  FROM public.evaluation_cases c
  LEFT JOIN response_per_case rc ON rc.evaluation_case_id=c.id
  GROUP BY c.run_id
)
SELECT r.id AS run_id, r.workspace_id, r.name, r.status, r.created_at,
       COALESCE(cr.case_count,0)::bigint AS case_count,
       COALESCE(cr.successful_responses,0)::bigint AS successful_responses,
       COALESCE(cr.failed_responses,0)::bigint AS failed_responses,
       cr.estimated_cost_usd,
       ROUND(cr.avg_latency_ms::numeric,2) AS avg_latency_ms,
       ROUND(cr.avg_judge_score::numeric,2) AS avg_judge_score
FROM public.evaluation_runs r
LEFT JOIN case_per_run cr ON cr.run_id=r.id;

CREATE OR REPLACE VIEW public.v_model_leaderboard
WITH (security_invoker = true)
AS
WITH score_per_response AS (
  SELECT response_id, AVG(overall_score) AS avg_score
  FROM public.judge_scores GROUP BY response_id
)
SELECT mc.id AS model_config_id, mc.workspace_id, mc.display_name, mc.provider, mc.model_id,
       COUNT(mr.id) FILTER (WHERE mr.status='success') AS successful_responses,
       COUNT(mr.id) FILTER (WHERE mr.status='error') AS failed_responses,
       ROUND(AVG(s.avg_score)::numeric,2) AS avg_score,
       ROUND(AVG(mr.latency_ms)::numeric,2) AS avg_latency_ms,
       SUM(mr.estimated_cost_usd) AS total_cost_usd
FROM public.model_configs mc
LEFT JOIN public.model_responses mr ON mr.model_config_id=mc.id
LEFT JOIN score_per_response s ON s.response_id=mr.id
GROUP BY mc.id,mc.workspace_id,mc.display_name,mc.provider,mc.model_id;
