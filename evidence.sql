-- Populate from your own billing and paired evaluation pipeline.
-- UTC YYYY-MM, normalized USD microdollars. Do not copy prompts or recordings.
CREATE TABLE vendor_close (
 month TEXT PRIMARY KEY, invoice_micro INTEGER NOT NULL,
 expected_events INTEGER NOT NULL, complete INTEGER NOT NULL
) STRICT;
CREATE TABLE provider_spend (
 month TEXT NOT NULL, event TEXT NOT NULL, usd_micro INTEGER NOT NULL,
 PRIMARY KEY(month,event)
) STRICT;
CREATE TABLE comparisons (
 month TEXT NOT NULL, candidate TEXT NOT NULL, job TEXT NOT NULL,
 original_micro INTEGER NOT NULL, candidate_micro INTEGER NOT NULL,
 original_pass INTEGER NOT NULL, candidate_pass INTEGER NOT NULL,
 original_ms INTEGER NOT NULL, candidate_ms INTEGER NOT NULL, max_ms INTEGER NOT NULL,
 PRIMARY KEY(month,candidate,job)
) STRICT;
