-- 1) Oregon service availability snapshot
SELECT
  state,
  facilities,
  mat_rate,
  cooccurring_rate,
  telehealth_rate,
  detox_rate
FROM state_summary
WHERE state = 'OR';

-- 2) Top 10 states by number of facilities
SELECT
  state,
  facilities,
  mat_rate,
  cooccurring_rate,
  avg_priority_score
FROM state_summary
ORDER BY facilities DESC
LIMIT 10;

-- 3) Oregon shortlist volume by city for Salesforce outreach planning
SELECT
  city,
  COUNT(*) AS facility_count,
  ROUND(AVG(priority_score), 1) AS avg_priority_score
FROM facilities
WHERE state = 'OR'
  AND has_outpatient = 1
  AND has_mat = 1
  AND has_cooccurring = 1
GROUP BY city
ORDER BY facility_count DESC, avg_priority_score DESC;

-- 4) Public outcomes trend
SELECT
  year,
  no_relapse_pct,
  would_refer_pct,
  sobriety_rate_pct
FROM public_outcomes
ORDER BY year;
