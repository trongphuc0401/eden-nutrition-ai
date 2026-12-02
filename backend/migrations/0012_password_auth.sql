-- Username/password authentication columns on users.
-- Safe to re-run; apply via backend/scripts/migrate.py.

ALTER TABLE users ADD COLUMN IF NOT EXISTS username VARCHAR(64);
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS users_username_key ON users (LOWER(username)) WHERE username IS NOT NULL;
