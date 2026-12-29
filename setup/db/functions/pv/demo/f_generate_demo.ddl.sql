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
DROP FUNCTION IF EXISTS pv.f_generate_demo(f_tenant_id INT, f_init BOOLEAN);
CREATE OR REPLACE FUNCTION pv.f_generate_demo(f_tenant_id INT, f_init BOOLEAN) 
RETURNS INT
AS
$$
DECLARE results INT;
DECLARE max_ts TIMESTAMP;
BEGIN
	DROP TABLE IF EXISTS t_solaredge;
	CREATE TEMPORARY TABLE t_solaredge
	AS
	WITH cte_ts AS (
		SELECT GREATEST(CASE WHEN f_init THEN NULL ELSE MAX(s2.ts) END, '4/1/2022') AS min_ts
		FROM pv.solaredge s2 
		WHERE s2.tenant_id = f_tenant_id 
	)
	SELECT 
		s.ts,
		pv.f_randomize(AVG(s.value), TRUE) AS value,
		f_tenant_id                        AS tenant_id
	FROM cte_ts t
	INNER JOIN pv.solaredge s
          ON s.ts > t.min_ts
	INNER JOIN tenant.profile p 
          ON p.id = s.tenant_id 
         AND NOT p.is_demo
	GROUP BY 1
	ORDER BY 1 ASC
	LIMIT 10000;


	DROP TABLE IF EXISTS t_energa;
	CREATE TEMPORARY TABLE t_energa
	AS
	WITH cte_ts AS (
		SELECT GREATEST(CASE WHEN f_init THEN NULL ELSE MAX(e2.ts) END, '4/1/2022') AS min_ts
		FROM pv.energa e2 
		WHERE e2.tenant_id = f_tenant_id 
	)
	, cte_zone_1 AS (
		SELECT 
			e.ts,
			e.estimated,
			e.producer,
			LEAST(pv.f_randomize(AVG(e.zone_1), e.producer), MIN(COALESCE(s.value, 0))) AS zone_1
		FROM cte_ts t
		INNER JOIN pv.energa e 
            ON e.ts > t.min_ts
		INNER JOIN tenant.profile p 
            ON p.id = e.tenant_id 
           AND NOT p.is_demo
		LEFT  JOIN t_solaredge s
            ON s.ts = e.ts
		GROUP BY 1, 2, 3
		ORDER BY 1 ASC
		LIMIT 10000	
	)	
	, cte_zone_2 AS (
		SELECT 
			e.ts,
			e.estimated,
			e.producer,
			CASE
				WHEN e.producer 
				THEN GREATEST(LEAST(pv.f_randomize(AVG(e.zone_2), TRUE), 0.99*MIN(COALESCE(s.value, 0)) - 1.01*MAX(z1.zone_1)), 0)
				ELSE pv.f_randomize(AVG(e.zone_2), FALSE)
			END AS zone_2
		FROM cte_ts t
		INNER JOIN pv.energa e 
            ON e.ts > t.min_ts
		INNER JOIN tenant.profile p 
            ON p.id = e.tenant_id 
           AND NOT p.is_demo
		INNER JOIN cte_zone_1 z1
            ON z1.ts = e.ts
           AND z1.estimated = e.estimated
           AND z1.producer  = e.producer
		LEFT  JOIN t_solaredge s
            ON s.ts = e.ts
		GROUP BY 1, 2, 3
		ORDER BY 1 ASC
		LIMIT 10000	
	)	
	, cte_zone_3 AS (
		SELECT 
			e.ts,
			e.estimated,
			e.producer,
			CASE
				WHEN e.producer 
				THEN GREATEST(LEAST(pv.f_randomize(AVG(e.zone_3), TRUE), 0.99*MIN(COALESCE(s.value, 0)) - 1.01*MAX(z1.zone_1) - 1.01*MAX(z2.zone_2)), 0)
				ELSE pv.f_randomize(AVG(e.zone_3), FALSE) 
			END AS zone_3
		FROM cte_ts t
		INNER JOIN pv.energa e 
            ON e.ts > t.min_ts
		INNER JOIN tenant.profile p 
            ON p.id = e.tenant_id 
           AND NOT p.is_demo
		INNER JOIN cte_zone_1 z1
            ON z1.ts = e.ts
           AND z1.estimated = e.estimated
           AND z1.producer  = e.producer
		INNER JOIN cte_zone_2 z2
            ON z2.ts = e.ts
           AND z2.estimated = e.estimated
           AND z2.producer  = e.producer
		LEFT  JOIN t_solaredge s
            ON s.ts = e.ts
		GROUP BY 1, 2, 3
		ORDER BY 1 ASC
		LIMIT 10000	
	)	
	SELECT 
		e.ts,
		e.estimated,
		e.producer,
		z1.zone_1,
		z2.zone_2,
		z3.zone_3,
		AVG(e.tariff_avg) AS tariff_avg,
		f_tenant_id		  AS tenant_id
	FROM cte_ts t
	INNER JOIN pv.energa e 
          ON e.ts > t.min_ts
	INNER JOIN tenant.profile p 
          ON p.id = e.tenant_id 
         AND NOT p.is_demo
	INNER JOIN cte_zone_1 z1
          ON z1.ts = e.ts
         AND z1.estimated = e.estimated
         AND z1.producer  = e.producer
	INNER JOIN cte_zone_2 z2
          ON z2.ts = e.ts
         AND z2.estimated = e.estimated
         AND z2.producer  = e.producer
	INNER JOIN cte_zone_3 z3
          ON z3.ts = e.ts
         AND z3.estimated = e.estimated
         AND z3.producer  = e.producer
	GROUP BY 1, 2, 3, 4, 5, 6
	ORDER BY 1 ASC
	LIMIT 10000;

	SELECT MAX(e.ts) INTO max_ts
	FROM t_energa e
	INNER JOIN t_solaredge s 
          ON e.ts = s.ts;

	WITH cte AS (
		SELECT 
			f_tenant_id                                                        AS tenant_id,
			e.ts                                                               AS ts,
			FALSE                                                              AS estimated,
			COALESCE(AVG(CASE WHEN e.producer THEN e.zone_1 ELSE NULL END), 0) AS zone_1_p,
			COALESCE(AVG(CASE WHEN e.producer THEN e.zone_2 ELSE NULL END), 0) AS zone_2_p,
			COALESCE(AVG(CASE WHEN e.producer THEN e.zone_3 ELSE NULL END), 0) AS zone_3_p,
			COALESCE(AVG(CASE WHEN e.producer THEN NULL ELSE e.zone_1 END), 0) AS zone_1_c,
			COALESCE(AVG(CASE WHEN e.producer THEN NULL ELSE e.zone_2 END), 0) AS zone_2_c,
			COALESCE(AVG(CASE WHEN e.producer THEN NULL ELSE e.zone_3 END), 0) AS zone_3_c,
			AVG(COALESCE(s.value, 0))                                          AS pv_value
		FROM t_energa e
		LEFT JOIN t_solaredge s 
		       ON e.ts = s.ts	
		GROUP BY 1, 2, 3
	)
	SELECT COUNT(*) INTO results
	FROM cte
	WHERE pv_value > (zone_1_p + zone_2_p + zone_3_p)
	   OR pv_value + (zone_1_c + zone_2_c + zone_3_c) < (zone_1_p + zone_2_p + zone_3_p)
	;	   

	IF f_init THEN
		DELETE FROM pv.solaredge 			WHERE tenant_id = f_tenant_id; 
		DELETE FROM pv.energa 				WHERE tenant_id = f_tenant_id; 
		DELETE FROM pv.energy 				WHERE tenant_id = f_tenant_id;
		DELETE FROM pv.energa_storage WHERE tenant_id = f_tenant_id;
	END IF;

	INSERT INTO pv.solaredge 
    (ts, value, tenant_id) 
		SELECT * 
    FROM t_solaredge 
    WHERE ts <= max_ts
	ON CONFLICT DO NOTHING; 
		
	INSERT INTO pv.energa 
    (ts, estimated, producer, zone_1, zone_2, zone_3, tariff_avg, tenant_id)
		SELECT * 
    FROM t_energa 
    WHERE ts <= max_ts
	ON CONFLICT DO NOTHING;

	RETURN results;
END;
$$ 
LANGUAGE 'plpgsql' STRICT;
