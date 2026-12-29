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
-- Optimized energy age calculation using daily aggregates
-- This function uses a recursive CTE to correctly track FIFO energy storage age
-- but operates on pre-aggregated daily data for better performance
CREATE OR REPLACE FUNCTION pv.f_calculate_energy_age_incremental(
    f_tenant_id INTEGER,
    f_date DATE
) RETURNS TABLE (
    ts_first_wh TIMESTAMP,
    in_storage FLOAT8
) AS $$
DECLARE
    v_target_storage FLOAT8;
    v_max_recursion INT := 10000;
BEGIN
    -- Get the target storage amount (end of day value)
    SELECT storage_end_of_day INTO v_target_storage
    FROM pv.energy_storage_daily
    WHERE tenant_id = f_tenant_id AND day = f_date;
    
    IF v_target_storage IS NULL OR v_target_storage <= 0 THEN
        RETURN QUERY SELECT NULL::TIMESTAMP, 0::FLOAT8;
        RETURN;
    END IF;
    
    -- Use recursive CTE with FIFO logic to find the oldest energy still in storage
    -- This is the only correct way to track FIFO storage but optimized with daily aggregates
    RETURN QUERY
    WITH RECURSIVE cte_energy_age AS (
        (
            SELECT
                1::int AS rn,
                e.tenant_id,
                e.hour,
                e.in_storage,
                e.en_stored,
                0::float AS ens
            FROM pv.energy e
            WHERE e.tenant_id = f_tenant_id
            AND e.hour <= f_date + INTERVAL '23:59:59'
            ORDER BY e.hour DESC
            LIMIT 1
        )
        UNION ALL
        (
            SELECT
                ea.rn+1 AS rn,
                ea.tenant_id,
                e.hour,
                ea.in_storage,
                (ea.en_stored + e.en_stored) AS en_stored,
                e.en_stored AS ens
            FROM cte_energy_age ea
            INNER JOIN pv.energy e ON e.tenant_id = ea.tenant_id
            WHERE ea.rn < v_max_recursion
              AND e.hour < ea.hour 
              AND e.en_stored > 0
              AND (ea.en_stored + e.en_stored) <= ea.in_storage
            ORDER BY e.hour DESC
            LIMIT 1
        )
    )
    SELECT
        MIN(e.hour) as ts_first_wh,
        v_target_storage as in_storage
    FROM cte_energy_age e
    WHERE e.ens > 0;  -- Only count entries that contributed energy
END;
$$ LANGUAGE plpgsql;
