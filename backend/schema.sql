CREATE TABLE IF NOT EXISTS analytics_records (
    id BIGSERIAL PRIMARY KEY,
    metric_date DATE NOT NULL,
    region VARCHAR(32) NOT NULL,
    category VARCHAR(48) NOT NULL,
    channel VARCHAR(32) NOT NULL,
    status VARCHAR(24) NOT NULL,
    revenue NUMERIC(12, 2) NOT NULL CHECK (revenue >= 0),
    cost NUMERIC(12, 2) NOT NULL CHECK (cost >= 0),
    units_sold INTEGER NOT NULL CHECK (units_sold >= 0)
);

CREATE INDEX IF NOT EXISTS idx_analytics_date_region
    ON analytics_records (metric_date, region);

CREATE INDEX IF NOT EXISTS idx_analytics_category_channel
    ON analytics_records (category, channel);

CREATE INDEX IF NOT EXISTS idx_analytics_status
    ON analytics_records (status);
