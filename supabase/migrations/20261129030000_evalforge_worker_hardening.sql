-- Align job status values with the worker's atomic claim function.
ALTER TABLE public.evaluation_jobs DROP CONSTRAINT IF EXISTS evaluation_jobs_status_check;
ALTER TABLE public.evaluation_jobs ADD CONSTRAINT evaluation_jobs_status_check
  CHECK (status = ANY (ARRAY['queued','processing','completed','failed']));

-- Only the server-side worker may claim jobs. This function is SECURITY DEFINER
-- because it must atomically claim across concurrent worker replicas.
REVOKE ALL ON FUNCTION public.claim_next_evaluation_job(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.claim_next_evaluation_job(text) FROM anon;
REVOKE ALL ON FUNCTION public.claim_next_evaluation_job(text) FROM authenticated;
GRANT EXECUTE ON FUNCTION public.claim_next_evaluation_job(text) TO service_role;

-- Optional per-model pricing. Null rates deliberately mean cost is unknown,
-- not zero; this prevents misleading cost dashboards.
ALTER TABLE public.model_configs
  ADD COLUMN IF NOT EXISTS input_usd_per_million numeric(12,6),
  ADD COLUMN IF NOT EXISTS output_usd_per_million numeric(12,6);

-- Foreign-key indexes for the main evaluation query paths.
CREATE INDEX IF NOT EXISTS idx_dataset_items_dataset_id ON public.dataset_items(dataset_id);
CREATE INDEX IF NOT EXISTS idx_model_configs_workspace_id ON public.model_configs(workspace_id);
CREATE INDEX IF NOT EXISTS idx_evaluation_runs_workspace_created ON public.evaluation_runs(workspace_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_evaluation_cases_run_index ON public.evaluation_cases(run_id, case_index);
CREATE INDEX IF NOT EXISTS idx_model_responses_case ON public.model_responses(evaluation_case_id);
CREATE INDEX IF NOT EXISTS idx_model_responses_config ON public.model_responses(model_config_id);
CREATE INDEX IF NOT EXISTS idx_judge_scores_response ON public.judge_scores(response_id);
CREATE INDEX IF NOT EXISTS idx_annotation_tasks_workspace_status ON public.annotation_tasks(workspace_id, status);
CREATE INDEX IF NOT EXISTS idx_preference_pairs_task ON public.preference_pairs(annotation_task_id);
CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON public.evaluation_jobs(status, created_at);
CREATE INDEX IF NOT EXISTS idx_pairwise_decisions_workspace_case ON public.pairwise_judge_decisions(workspace_id, evaluation_case_id);
