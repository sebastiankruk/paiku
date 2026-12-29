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
-- Function to sync daily storage changes from pv.energy table
-- This aggregates hourly energy data to daily summaries for faster calculations
CREATE OR REPLACE FUNCTION pv.f_sync_energy_storage_daily(
    f_tenant_id INTEGER,
    f_date DATE
) RETURNS VOID AS $$
BEGIN
    INSERT INTO pv.energy_storage_daily (tenant_id, day, energy_stored, energy_consumed, storage_end_of_day)
    SELECT
        f_tenant_id,
        f_date,
        COALESCE(SUM(CASE WHEN en_stored > 0 THEN en_stored ELSE 0 END), 0) as energy_stored,
        COALESCE(SUM(CASE WHEN en_stored < 0 THEN ABS(en_stored) ELSE 0 END), 0) as energy_consumed,
        COALESCE(
            (SELECT in_storage FROM pv.energy 
             WHERE tenant_id = f_tenant_id 
               AND DATE(hour) = f_date 
             ORDER BY hour DESC LIMIT 1),
            0
        ) as storage_end_of_day
    FROM pv.energy
    WHERE tenant_id = f_tenant_id
      AND DATE(hour) = f_date
    HAVING COUNT(*) > 0  -- Only insert if there's data for this day
    ON CONFLICT (tenant_id, day) 
    DO UPDATE SET
        energy_stored = EXCLUDED.energy_stored,
        energy_consumed = EXCLUDED.energy_consumed,
        storage_end_of_day = EXCLUDED.storage_end_of_day;
END;
$$ LANGUAGE plpgsql;
