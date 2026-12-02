-- Schema for the traction load flow results (SQLite)

DROP TABLE IF EXISTS fact_timeseries;
DROP TABLE IF EXISTS dim_scenario;

CREATE TABLE dim_scenario (
    scenario            TEXT PRIMARY KEY,
    scenario_order      INTEGER NOT NULL,
    headway_emu_min     REAL,
    headway_express_min REAL,
    headway_freight_min REAL
);

CREATE TABLE fact_timeseries (
    scenario             TEXT NOT NULL REFERENCES dim_scenario(scenario),
    feeding              TEXT NOT NULL,        -- 'Bridged (SP closed)' / 'Isolated (SP open)'
    time_min             REAL NOT NULL,
    n_trains             INTEGER,
    load_mw              REAL,
    v_min_kv             REAL,                 -- lowest pantograph voltage in the section
    v_min_chainage_km    REAL,
    v_max_kv             REAL,
    s_tss_a_mva          REAL,
    s_tss_b_mva          REAL,
    tss_max_loading_pct  REAL,
    loss_mw              REAL,
    converged            INTEGER NOT NULL,     -- 0 = no load flow solution (voltage collapse)
    PRIMARY KEY (scenario, feeding, time_min)
);

CREATE INDEX idx_fact_feeding ON fact_timeseries (feeding);
