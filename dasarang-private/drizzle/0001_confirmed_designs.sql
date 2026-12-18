CREATE TABLE plan_sessions (
 token_hash TEXT PRIMARY KEY,
 key_box TEXT NOT NULL,
 revision INTEGER NOT NULL,
 expires INTEGER NOT NULL
);
--> statement-breakpoint
CREATE INDEX plan_sessions_expiry ON plan_sessions(expires);
--> statement-breakpoint
CREATE TABLE confirmed_designs (
 id TEXT PRIMARY KEY,
 created INTEGER NOT NULL,
 summary BLOB NOT NULL,
 snapshot BLOB NOT NULL
);
--> statement-breakpoint
CREATE INDEX confirmed_designs_created ON confirmed_designs(created DESC,id DESC);
