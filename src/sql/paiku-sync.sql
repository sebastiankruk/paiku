-- Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
--
-- This program is free software: you can redistribute it and/or modify
-- it under the terms of the GNU Affero General Public License as published
-- by the Free Software Foundation, either version 3 of the License, or
-- (at your option) any later version.
--
-- This program is distributed in the hope that it will be useful,
-- but WITHOUT ANY WARRANTY; without even the implied warranty of
-- MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
-- GNU Affero General Public License for more details.
--
-- You should have received a copy of the GNU Affero General Public License
-- along with this program. If not, see <https://www.gnu.org/licenses/>.
-- DROP FUNCTION pv.f_check_sync(2 INT);
-- CREATE OR REPLACE FUNCTION pv.f_check_sync(2 INT)
-- RETURNS TABLE (
-- 		tenant_id INTEGER,
-- 		needs_bill_prior_april22 BOOL, 
-- 		incorrect_bill_dates BOOL, 
-- 		needs_storage_sync BOOL,
-- 		sync_start_time TIMESTAMP
-- 		) 
-- AS $$
WITH 
-- energy start/stop produce and ingest dates - for period before April 1, 2022
cte_energa_prior_april22 AS (
	SELECT 
		tenant_id,
		MIN(ts) AS min_ts,
		MAX(ts) AS max_ts,
		MIN(ingest_ts) AS min_update,
		MAX(ingest_ts) AS max_update
	FROM pv.energa
	WHERE ts < '4/1/2022' 
	  AND (2 IS NULL OR tenant_id = 2)
	GROUP BY 1
)
-- energy start/stop produce and ingest dates - for the whole history
, cte_energa AS (
	SELECT 
		tenant_id,
		MIN(ts) AS min_ts,
		MAX(ts) AS max_ts,
		MIN(ingest_ts) AS min_update,
		MAX(ingest_ts) AS max_update
	FROM pv.energa
	WHERE (2 IS NULL OR tenant_id = 2)
	GROUP BY 1
)
-- virtual storage calculations - start/stop period and updates - for period before April 1, 2022
, cte_energa_storage_prior_april22 AS (
	SELECT 
		tenant_id,
		MIN(hour) AS min_ts,
		MAX(hour) AS max_ts,
		MIN(create_ts) AS min_update,
		MAX(create_ts) AS max_update
	FROM pv.energa_storage
	WHERE hour < '4/1/2022'
	  AND (2 IS NULL OR tenant_id = 2)
	GROUP BY 1
)
-- virtual storage calcualtions - start/stop period and updates for the whole history
, cte_energa_storage AS (
	SELECT 
		tenant_id,
		MIN(hour) AS min_ts,
		MAX(hour) AS max_ts,
		MIN(create_ts) AS min_update,
		MAX(create_ts) AS max_update
	FROM pv.energa_storage
    WHERE (2 IS NULL OR tenant_id = 2)
	GROUP BY 1
)
-- gaps in energy bills 
, cte_bills_gaps AS (
	SELECT 
		tenant_id,
		period_start,
		period_end,
		update_ts,
		LAG(period_end) OVER (ORDER BY period_start ASC) AS prev_period_end,
		period_start - LAG(period_end) OVER (ORDER BY period_start ASC) AS gap,
		COALESCE( (period_start - LAG(period_end) OVER (ORDER BY period_start ASC)) BETWEEN INTERVAL '0' day AND INTERVAL '1' day, TRUE) AS no_gap,
		COALESCE( (period_start - LAG(period_end) OVER (ORDER BY period_start ASC)) < INTERVAL '0' day, FALSE) AS negative_gap
	FROM costs.energa_bills
    WHERE (2 IS NULL OR tenant_id = 2)
	ORDER BY tenant_id ASC, period_start ASC
)
-- bills for periods before April 1, 2022
, cte_bills_prior_april22 AS (
	SELECT 
		tenant_id,
		MIN(period_start) AS min_period_start,
		MAX(period_end) AS max_period_end,
		MIN(update_ts) AS min_update,
		MAX(update_ts) AS max_update,
		BOOL_AND(no_gap) AS no_gaps,
		BOOL_OR(negative_gap) AS negative_gaps
	FROM cte_bills_gaps
	WHERE period_start < '4/1/2023'
      AND (2 IS NULL OR tenant_id = 2)
	GROUP BY 1
-- 	;
)
-- checking gaps in bills before April 1, 2022
, cte_bill_gaps_agg AS (
	SELECT 
		tenant_id,
		BOOL_AND(no_gap) AS no_gaps,
		BOOL_OR(negative_gap) AS negative_gaps
	FROM cte_bills_gaps
  WHERE (2 IS NULL OR tenant_id = 2)
	GROUP BY 1
)
, cte_too_old_storage AS (
	SELECT 
		e.tenant_id, 
		MIN(s.hour) AS min_hour
	FROM pv.energa e
	INNER JOIN pv.energa_storage s 
			ON s.tenant_id = e.tenant_id 
			AND s.hour = e.ts 
			AND s.create_ts < e.ingest_ts
  WHERE (2 IS NULL OR e.tenant_id = 2)
	GROUP BY 1
)
, cte_bills_to_update AS (
	SELECT 
		b.tenant_id,
		b.period_start,
		b.update_ts
	FROM costs.energa_bills b
	LEFT JOIN pv.energa_storage s 
		   ON s.tenant_id = b.tenant_id
		  AND s.hour >= b.period_start
		  AND s.hour < b.period_end
  WHERE (2 IS NULL OR b.tenant_id = 2)
	GROUP BY 1, 2, 3
	HAVING b.update_ts > MIN(s.create_ts)
)
, cte_storage_refresh_after_bill AS (
	SELECT 
		bu.tenant_id,
		MIN(bu.period_start) AS min_period
	FROM cte_bills_to_update bu
	GROUP BY 1
) 
SELECT
	-- we need to have all calculations done in context of a tenant
	e.tenant_id,
	-- CASE 1: there are not bills for the period before April 1, 2022
	-- ACTION: inform users they need to deliver bills information for correct virtual storage calculations
	--  * MUST: energy produced before April 1, 2022
	--  * EITHER OF:
	--     * no bills at all
	--     * bills starts after minimal energy start date
	--     * bills end before max energy date (before April 1, 2022)
	--     * there are gaps in the bills
	COALESCE( ep.min_ts < '4/1/2022' AND ((b.min_period_start IS NULL) OR (b.min_period_start > e.min_ts) OR (b.max_period_end < '4/1/2022') OR (NOT b.no_gaps)), FALSE) AS needs_bill_prior_april22,
	-- CASE 2: bill dates are incorrect
	-- ACTION: inform users they need to fix bills as incorrectly aligned periods will affect calculations
	-- EITHER OF:
	--   * there are gaps in bill periods
	--   * bill periods overlap (negative gaps)
	COALESCE( NOT bg.no_gaps OR bg.negative_gaps, FALSE ) AS incorrect_bill_dates,
	-- CASE 3: storage calculation period is not in sync with energy production/consumption period
	-- ACTION: invalidate current storage cache for whole period or since given date
	COALESCE( 
		(s.min_ts != e.min_ts) OR 
		(s.min_update < e.min_update) OR
		(s.max_ts < e.max_ts) OR
		(s.max_update < e.max_update) OR
		(sr.min_period IS NOT NULL)
		, FALSE) AS needs_storage_sync,
	-- INVALIDATE cache since:
	LEAST(
		--   * when begining of periods are not in sync - invalidate the whole cache
		--   * when min energy ingest date is after min energy storage update date - we have to invalidate the whole cache
		CASE WHEN (s.min_ts != e.min_ts) OR (s.min_update < e.min_update) THEN TO_TIMESTAMP(0) ELSE NULL END,
		--   * when finish of period for storage is before the finish of energy data - use that date - we will simply need to update till the end of energy data period
		CASE WHEN s.max_ts < e.max_ts THEN e.max_ts ELSE NULL END,
		--   * when max energy ingest date is after max energy storate update date - determine last date for which storage update is after energy ingest
		CASE WHEN s.max_update < e.max_update THEN tos.min_hour ELSE NULL END,
		--   * when at least one bill was updated after energy storage data for that period was updated
		--   * otherwise don't invalidate cache in what ever way
		sr.min_period
	)
	AS sync_start_time,
	s.min_ts != e.min_ts,
	s.min_update < e.min_update,
	s.max_ts < e.max_ts,
	s.max_update < e.max_update,
	sr.min_period IS NOT NULL
	-- INVALIDATE cache since:

FROM cte_energa e
LEFT JOIN cte_energa_prior_april22 ep USING (tenant_id)
LEFT JOIN cte_energa_storage s USING (tenant_id)
LEFT JOIN cte_energa_storage_prior_april22 sp USING (tenant_id)
LEFT JOIN cte_bills_prior_april22 b USING (tenant_id)
LEFT JOIN cte_bill_gaps_agg bg USING (tenant_id)
LEFT JOIN cte_too_old_storage tos USING (tenant_id)
LEFT JOIN cte_storage_refresh_after_bill sr USING (tenant_id)
ORDER BY 1 ASC
-- $$
-- LANGUAGE SQL
;
-- SELECT pv.f_check_sync(NULL);

