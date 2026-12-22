-- Never export message bodies. This narrow demo recognizes two explicit patterns.
WITH candidates AS (
 SELECT artifact_id, run_day,
        CASE WHEN body LIKE '%@%.%' THEN 'EMAIL_LIKE'
             WHEN upper(body) GLOB '*M[0-9][0-9][0-9][0-9][0-9]*'
             THEN 'MEMBER_LIKE' END AS signal
 FROM artifacts
)
SELECT c.artifact_id, run_day, signal, coalesce(d.decision,'pending') AS decision
FROM candidates c LEFT JOIN decisions d USING(artifact_id)
WHERE signal IS NOT NULL ORDER BY c.artifact_id;
