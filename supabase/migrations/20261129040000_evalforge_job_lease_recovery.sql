-- Recover abandoned worker leases and stop jobs that exhausted retries.
CREATE OR REPLACE FUNCTION public.claim_next_evaluation_job(p_worker_name text DEFAULT 'evalforge-worker')
RETURNS SETOF public.evaluation_jobs
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE claimed public.evaluation_jobs;
BEGIN
  UPDATE public.evaluation_jobs
     SET status='failed',
         finished_at=now(),
         last_error='Worker lease expired after the retry limit.'
   WHERE status='processing'
     AND claimed_at < now() - interval '15 minutes'
     AND attempts >= max_attempts;

  UPDATE public.evaluation_jobs
     SET status='processing',
         claimed_at=now(),
         worker_claim_token=gen_random_uuid(),
         worker_name=p_worker_name,
         attempts=attempts+1
   WHERE id=(
     SELECT id FROM public.evaluation_jobs
      WHERE attempts < max_attempts
        AND (status='queued' OR (status='processing' AND claimed_at < now() - interval '15 minutes'))
      ORDER BY created_at
      FOR UPDATE SKIP LOCKED
      LIMIT 1
   )
  RETURNING * INTO claimed;

  IF claimed.id IS NOT NULL THEN RETURN NEXT claimed; END IF;
  RETURN;
END;
$$;
REVOKE ALL ON FUNCTION public.claim_next_evaluation_job(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.claim_next_evaluation_job(text) FROM anon;
REVOKE ALL ON FUNCTION public.claim_next_evaluation_job(text) FROM authenticated;
GRANT EXECUTE ON FUNCTION public.claim_next_evaluation_job(text) TO service_role;
