-- Adapt table/column names and the UTC window to one closed flat plan.
-- Only a local numeric group, request sequence and model cost leave the query.
WITH ordered AS (
  SELECT dense_rank() OVER (ORDER BY account_id) AS grp,
         row_number() OVER (PARTITION BY account_id ORDER BY served_at, event_id) AS seq,
         CASE WHEN account_id IS NULL OR event_id IS NULL THEN NULL ELSE cost_usd END AS cost_usd
  FROM usage_events
  WHERE plan_id = 'standard' AND served_at >= '2026-11-01' AND served_at < '2026-12-01'
)
SELECT grp, seq, cost_usd FROM ordered ORDER BY grp, seq;
