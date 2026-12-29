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
DROP FUNCTION IF EXISTS pv.f_date_trunc(f_ts TIMESTAMP, f_range_begin VARCHAR, f_range_end VARCHAR);
CREATE OR REPLACE FUNCTION pv.f_date_trunc(f_ts TIMESTAMP, f_range_begin VARCHAR, f_range_end VARCHAR)
RETURNS TIMESTAMP
AS $$
WITH cte AS (
	SELECT EXTRACT(epoch FROM (
				CAST(f_range_end   AS TIMESTAMP) -
				CAST(f_range_begin AS TIMESTAMP))
			) / 86400.0 AS period_length_in_days
)
SELECT
	to_timestamp(
		extract(
			epoch FROM DATE_TRUNC(
				CASE
					WHEN period_length_in_days <= 7   THEN 'hour'
					WHEN period_length_in_days <= 90  THEN 'day'
					WHEN period_length_in_days <= 730 THEN 'week'
					ELSE 'month'
				END
		, f_ts)))::TIMESTAMP
FROM cte
$$
LANGUAGE SQL IMMUTABLE;
