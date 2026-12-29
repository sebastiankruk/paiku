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
-- # TODO:
-- # - function to calcualte data for bill for the given timeframe
-- # - function to calculate the value on the invoice

SELECT
	MAX(b.period_end) IS NULL
FROM costs.energa_bills b
WHERE b.tenant_id = 2;






BEGIN;

TRUNCATE costs.energa_bills;

ROLLBACK;

WITH cte_dates_energa AS (
	SELECT 
		MIN(e.ts) AS energa_start,
		MAX(e.ts) AS energa_end
	FROM pv.energa e
	WHERE e.tenant_id = 2
)
, cte_dates_bill AS (
	SELECT 
		MAX(b.period_end) AS last_energa_bill
	FROM costs.energa_bills b
	WHERE b.tenant_id = 2
)
SELECT
	COALESCE(b.last_energa_bill + interval '1' day, 
					 e.energa_start,
					 CURRENT_DATE - interval '2' month)	AS bill_start,
	LEAST(
		COALESCE(b.last_energa_bill + interval '1' day, 
					 	 e.energa_start,
					 	 CURRENT_DATE - interval '2' month) + interval '2' month,
		CURRENT_DATE
	) AS bill_end,
	e.energa_start,
	e.energa_end,
	b.last_energa_bill
FROM cte_dates_energa e,
		 cte_dates_bill b
;

ROLLBACK;

SELECT MIN((CURRENT_DATE - interval '1' month)::date + interval '2' month, CURRENT_DATE);

SELECT LEAST(((CURRENT_DATE - interval '1' month)::date + interval '2' month)::date, CURRENT_DATE);


-- cases
-- 0. no energa data, no bill data							- return last two months to this day 
-- 1. no bill data															- up to two months (max today) from energa start
-- 2. bill data finish before end of energa			- up to two months (max today) from bill date finish + 1 day
-- 3. no energa data														- up to two months (max today) from bill date finish + 1 day
-- 4. bill date finish after energa time range	-	up to two months (max today) from bill date finish + 1 day
-- 5. energa time range after last bill date		- up to two months (max today) from bill date finish + 1 day

SELECT * FROM pv.energa LIMIT 10;
SELECT * FROM costs.energa_bills LIMIT 10;


SELECT
    f_last(es.acc_consumed) - f_first(es.acc_consumed) 	  AS acc_consumed,
    f_last(es.acc_produced) - f_first(es.acc_produced) 	  AS acc_produced,    
    TO_CHAR(min(es.hour), 'yyyy-mm-dd HH24:MM')           AS period_start,
    TO_CHAR(max(es.hour), 'yyyy-mm-dd HH24:MM')           AS period_end,
    f_month_diff(min(es.hour)::date, max(es.hour)::date)  AS periods_count,           -- liczba okresów (Mn)
    sum(es.consumed)                                      AS positive_balance_sum,    -- pobranie energii - energia czynna
    sum(es.produced)                                      AS negative_balance_sum,    -- wprowadzenie energii do sieci - energia czynna oddanie

    avg(p.peak_value)                                     AS peak_value,              -- Moc źródła
    avg(p.vstorage_coef)                                  AS vstorage_coef,           -- Współczynnik korekty
    round(f_last(es.consumed_from_storage))               AS consumed_from_vstorage,  -- Pobrane z magazynu  --TODO
    round(sum(p.vstorage_coef*es.produced))               AS sent_to_vstorage,        -- Skorygowane wprowadzenie do sieci
    round(sum(es.consumed))                               AS consumed_in_total,       -- Pobór z sieci
    round(f_last(es.consumed_from_energa))                AS consumed_from_energa,    -- Saldo bieżące energii  - Energia czynna całodobowa
    f_last(es.in_storage)                                 AS stored_in_vstorage,      -- Razem w magazynie
    
    round(sum(p.vstorage_coef*es.produced))/1000          AS active_energy_excise     -- Energia czynna całodobowa akcyzja
FROM pv.energa_storage es
LEFT JOIN tenant.power p 
  ON p.tenant_id = 2 -- TODO 
  AND (p.valid_to IS NULL OR (p.valid_from >= es.hour AND p.valid_to <= es.hour ))
-- WHERE es.hour BETWEEN '01/14/2022' AND '03/31/2022'
-- WHERE es.hour BETWEEN '2021-10-19' AND '2021-11-13'
-- WHERE es.hour BETWEEN '2021-11-13' AND '2022-1-14'
WHERE es.hour BETWEEN '2022-11-13' AND '2023-3-14'
  AND es.tenant_id = 2; -- TODO


select extract(month from age('3/1/2023'::timestamp, '1/1/2023'::timestamp));
select fn_month_diff('10/19/2021', '11/13/2021');

select *
from pv.energa_storage 
where hour = '1/14/2022';

truncate pv.energa_storage;

SELECT 
	sum(s.produced) as produced, 
	sum(s.consumed) as consumed 
	--, 
	-- last(s.acc_produced) as acc_produced,
	-- last(s.acc_consumed) as acc_consumed,
	-- last(s.in_storage) as in_storage, 
	-- last(s.consumed_from_storage) as consumed_from_storage, 
	-- last(s.consumed_from_energa) as consumed_from_energa
FROM pv.f_energa_storage(2) s
WHERE s.hour >= '10/19/2021' AND s.hour < '11/13/2021'
;

SELECT 
	id,  
	start_date,
	finish_date,
	lag(finish_reading) OVER (ORDER BY start_date) AS prev_start_reading,
	start_reading,
	lag(finish_reading) OVER (ORDER BY start_date) - start_reading,
	finish_reading
FROM energa_readings
WHERE NOT consumed
ORDER BY start_date ASC;

WITH daily AS (
	SELECT 
		ts::date as dt,
		SUM(zone_1) AS energy,
		NOT producer AS consumed
	FROM pv.energa
	WHERE zone_1 IS NOT NULL
	GROUP BY 1, 3
	ORDER BY 1 ASC
)
, compare AS (
	SELECT 
		dt,
		SUM(SUM(energy)) OVER (ORDER BY dt ASC) AS sum_of_energy,
		e.finish_reading
	FROM daily d
	LEFT JOIN energa_readings e ON e.finish_date = d.dt AND e.consumed = d.consumed
	WHERE NOT d.consumed
	GROUP BY 1, 3
	ORDER BY 1 ASC
)
SELECT
	dt,
	sum_of_energy,
	finish_reading,
	finish_reading - sum_of_energy
FROM compare
WHERE finish_reading IS NOT NULL
;

WITH daily_storage AS (
	SELECT
		tenant_id,
		hour::date as dt,
		SUM(produced)::decimal(10,3) AS sum_produced,
		SUM(consumed)::decimal(10,3) AS sum_consumed,
		f_last(acc_produced)::decimal(10,3) AS acc_produced,
		f_last(acc_consumed)::decimal(10,3) AS acc_consumed,
		f_last(in_storage)::decimal(10,3) AS in_storage
	FROM pv.energa_storage
	GROUP BY 1, 2
	ORDER BY 2 ASC
)
SELECT
	tenant_id,
	dt,
	SUM(SUM(sum_produced)) OVER (ORDER BY dt ASC) AS produced_energy,
	f_last(acc_produced)::decimal(10,3) AS acc_produced,
	SUM(SUM(sum_consumed)) OVER (ORDER BY dt ASC) AS consumed_energy,
	f_last(acc_consumed)::decimal(10,3) AS acc_consumed,
	f_last(in_storage)::decimal(10,3) AS in_storage
FROM daily_storage
GROUP BY 1, 2
ORDER BY 2 ASC
;

SELECT * FROM pg_stat_activity WHERE state = 'active' and query not like '%pg_state_activity%';

SELECT pg_cancel_backend(pid), pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'active'  and query not like '%pg_state_activity%';


