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
SELECT
    ROUND((f_last(es.acc_consumed) - f_first(es.acc_consumed))::numeric, 2)  AS acc_consumed,
    ROUND((f_last(es.acc_produced) - f_first(es.acc_produced))::numeric, 2)  AS acc_produced,    
    COALESCE(TO_CHAR(min(es.hour), 'yyyy-mm-dd'), :period_start)             AS period_start,
    COALESCE(TO_CHAR(max(es.hour), 'yyyy-mm-dd'), :period_end)               AS period_end,
    f_month_diff(min(es.hour)::date, max(es.hour)::date)                     AS periods_count,           -- liczba okresów (Mn)
    ROUND(sum(es.consumed)::numeric, 2)                                      AS positive_balance_sum,    -- pobranie energii - energia czynna
    ROUND(sum(es.produced)::numeric, 2)                                      AS negative_balance_sum,    -- wprowadzenie energii do sieci - energia czynna oddanie

    ROUND(avg(p.peak_value)::numeric, 2)                                     AS peak_value,              -- Moc źródła
    ROUND(avg(p.vstorage_coef)::numeric, 2)                                  AS vstorage_coef,           -- Współczynnik korekty
    ROUND(f_last(es.consumed_from_storage)::numeric, 2)                      AS consumed_from_vstorage,  -- Pobrane z magazynu  --TODO
    ROUND(sum(p.vstorage_coef*es.produced)::numeric, 2)                      AS sent_to_vstorage,        -- Skorygowane wprowadzenie do sieci
    ROUND(sum(es.consumed)::numeric, 2)                                      AS consumed_in_total,       -- Pobór z sieci
    ROUND(f_last(es.consumed_from_energa)::numeric, 2)                       AS consumed_from_energa,    -- Saldo bieżące energii  - Energia czynna całodobowa
    ROUND(f_last(es.in_storage)::numeric, 2)                                 AS stored_in_vstorage,      -- Razem w magazynie
    
    ROUND(sum(p.vstorage_coef*es.produced))/1000                             AS active_energy_excise,    -- Energia czynna całodobowa akcyzja

    'L'                                                                      AS zone
FROM pv.energa_storage es
LEFT JOIN tenant.power p
       ON p.tenant_id = :tenant_id
      AND p.valid_from <= es.hour
      AND (p.valid_to IS NULL OR p.valid_to >= es.hour)
WHERE es.tenant_id = :tenant_id
  AND es.hour >= CAST(:period_start AS timestamp)
  AND es.hour <  CAST(:period_end AS timestamp) + INTERVAL '1 second'
  ;
