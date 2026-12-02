-- Example queries on the simulation output.
-- Run after:  python sql/load_to_sqlite.py
-- Note: time steps with converged = 0 have no valid voltage and are treated as violations.

-- 1. Voltage compliance by scenario and feeding arrangement
SELECT  s.scenario_order,
        f.scenario,
        f.feeding,
        COUNT(*)                                                           AS steps,
        ROUND(AVG(f.load_mw), 1)                                           AS avg_load_mw,
        ROUND(100.0 * SUM(CASE WHEN f.converged = 0 OR f.v_min_kv < 19.0
                               THEN 1 ELSE 0 END) / COUNT(*), 1)           AS pct_below_19kv,
        SUM(CASE WHEN f.converged = 0 THEN 1 ELSE 0 END)                   AS no_solution_steps
FROM    fact_timeseries f
JOIN    dim_scenario s USING (scenario)
GROUP BY s.scenario_order, f.scenario, f.feeding
ORDER BY s.scenario_order, f.feeding;

-- 2. Worst solved time step for each scenario and feeding arrangement
SELECT scenario, feeding, time_min, n_trains, load_mw, v_min_kv, at_km
FROM (
    SELECT  scenario, feeding, time_min, n_trains,
            ROUND(load_mw, 1)           AS load_mw,
            ROUND(v_min_kv, 2)          AS v_min_kv,
            ROUND(v_min_chainage_km, 1) AS at_km,
            ROW_NUMBER() OVER (PARTITION BY scenario, feeding
                               ORDER BY v_min_kv ASC, time_min ASC) AS rn
    FROM    fact_timeseries
    WHERE   converged = 1
)
WHERE rn = 1
ORDER BY v_min_kv ASC;

-- 3. Where along the section does the lowest voltage occur? (5 km buckets, solved steps only)
SELECT  feeding,
        CAST(v_min_chainage_km / 5 AS INTEGER) * 5          AS from_km,
        CAST(v_min_chainage_km / 5 AS INTEGER) * 5 + 5      AS to_km,
        COUNT(*)                                            AS times_worst_point,
        ROUND(AVG(v_min_kv), 2)                             AS avg_v_min_kv
FROM    fact_timeseries
WHERE   converged = 1 AND scenario IN ('Base', 'Peak', 'Heavy')
GROUP BY feeding, from_km
ORDER BY feeding, from_km;

-- 4. How often does a substation transformer run above its 21.6 MVA rating?
SELECT  scenario, feeding,
        ROUND(100.0 * SUM(CASE WHEN tss_max_loading_pct > 100 THEN 1 ELSE 0 END)
              / COUNT(*), 1)                                AS pct_time_over_rating,
        ROUND(MAX(tss_max_loading_pct), 1)                  AS peak_loading_pct
FROM    fact_timeseries
WHERE   converged = 1
GROUP BY scenario, feeding
ORDER BY scenario, feeding;

-- 5. Benefit of bridging the sectioning post: difference in average lowest voltage
SELECT  b.scenario,
        ROUND(AVG(b.v_min_kv), 2)                           AS avg_v_min_bridged_kv,
        ROUND(AVG(i.v_min_kv), 2)                           AS avg_v_min_isolated_kv,
        ROUND(AVG(b.v_min_kv - i.v_min_kv), 2)              AS gain_kv
FROM    fact_timeseries b
JOIN    fact_timeseries i
          ON i.scenario = b.scenario AND i.time_min = b.time_min
WHERE   b.feeding = 'Bridged (SP closed)'
  AND   i.feeding = 'Isolated (SP open)'
  AND   b.converged = 1 AND i.converged = 1
GROUP BY b.scenario
ORDER BY gain_kv DESC;

-- 6. Five-minute moving average of the lowest voltage (Peak, isolated feed)
SELECT  time_min,
        ROUND(v_min_kv, 2) AS v_min_kv,
        ROUND(AVG(v_min_kv) OVER (ORDER BY time_min
                                  ROWS BETWEEN 9 PRECEDING AND CURRENT ROW), 2) AS moving_avg_5min
FROM    fact_timeseries
WHERE   scenario = 'Peak' AND feeding = 'Isolated (SP open)' AND converged = 1
ORDER BY time_min
LIMIT 20;
