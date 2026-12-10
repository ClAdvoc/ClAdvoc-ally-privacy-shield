PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS principals (
  id TEXT PRIMARY KEY, token_hash BLOB NOT NULL UNIQUE,
  created_at INTEGER NOT NULL, revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1))
);
CREATE TABLE IF NOT EXISTS cases (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES principals(id),
  created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL,
  UNIQUE(id, owner_id)
);
CREATE TABLE IF NOT EXISTS mappings (
  token TEXT PRIMARY KEY, case_id TEXT NOT NULL, owner_id TEXT NOT NULL,
  kind TEXT NOT NULL, fingerprint BLOB NOT NULL, sealed BLOB NOT NULL,
  created_at INTEGER NOT NULL,
  UNIQUE(case_id, kind, fingerprint),
  FOREIGN KEY(case_id, owner_id) REFERENCES cases(id, owner_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS reviews (
  id TEXT PRIMARY KEY, case_id TEXT NOT NULL, owner_id TEXT NOT NULL,
  provider TEXT NOT NULL, sealed BLOB NOT NULL, created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('pending','simulated')),
  policy_version TEXT NOT NULL, replacements INTEGER NOT NULL,
  FOREIGN KEY(case_id, owner_id) REFERENCES cases(id, owner_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES principals(id),
  case_id TEXT, event TEXT NOT NULL, count INTEGER NOT NULL, created_at INTEGER NOT NULL,
  FOREIGN KEY(case_id, owner_id) REFERENCES cases(id, owner_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS case_owner ON cases(owner_id,expires_at);
CREATE INDEX IF NOT EXISTS review_expiry ON reviews(expires_at);
CREATE INDEX IF NOT EXISTS event_owner ON events(owner_id,id);
PRAGMA user_version = 1;
