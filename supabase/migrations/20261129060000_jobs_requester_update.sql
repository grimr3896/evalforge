DROP POLICY IF EXISTS jobs_requester_update ON public.evaluation_jobs;
CREATE POLICY jobs_requester_update
ON public.evaluation_jobs
FOR UPDATE TO authenticated
USING (requested_by = (SELECT auth.uid()))
WITH CHECK (requested_by = (SELECT auth.uid()));
