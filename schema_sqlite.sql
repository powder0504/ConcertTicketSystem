BEGIN;
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL COLLATE NOCASE UNIQUE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'USER' CHECK(role IN ('USER','ADMIN'))
);
CREATE TABLE IF NOT EXISTS artists (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS venues (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL, UNIQUE(city,name)
);
CREATE TABLE IF NOT EXISTS shows (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, artist_id INTEGER NOT NULL REFERENCES artists(id),
 venue_id INTEGER NOT NULL REFERENCES venues(id), starts_at TEXT NOT NULL,
 listed INTEGER NOT NULL DEFAULT 1 CHECK(listed IN (0,1)), UNIQUE(venue_id,starts_at)
);
CREATE INDEX IF NOT EXISTS show_listing ON shows(listed,starts_at);
CREATE TABLE IF NOT EXISTS tiers (
 show_id INTEGER NOT NULL REFERENCES shows(id), code TEXT NOT NULL,
 price NUMERIC NOT NULL CHECK(price > 0), PRIMARY KEY(show_id,code)
);
CREATE TABLE IF NOT EXISTS seats (
 id INTEGER PRIMARY KEY, show_id INTEGER NOT NULL, tier TEXT NOT NULL, label TEXT NOT NULL,
 UNIQUE(show_id,label), FOREIGN KEY(show_id,tier) REFERENCES tiers(show_id,code)
);
CREATE TABLE IF NOT EXISTS orders (
 id TEXT PRIMARY KEY NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id),
 seat_id INTEGER NOT NULL REFERENCES seats(id), amount NUMERIC NOT NULL CHECK(amount > 0),
 status TEXT NOT NULL DEFAULT 'HELD' CHECK(status IN ('HELD','PAID','REFUNDED','EXPIRED')),
 created_at TEXT NOT NULL DEFAULT (datetime('now','+8 hours')), expires_at TEXT NOT NULL,
 active_seat INTEGER GENERATED ALWAYS AS (
   CASE WHEN status IN ('HELD','PAID') THEN seat_id END
 ) STORED
);
CREATE UNIQUE INDEX IF NOT EXISTS active_seat ON orders(active_seat);
CREATE INDEX IF NOT EXISTS user_history ON orders(user_id,created_at);
CREATE INDEX IF NOT EXISTS expiry_scan ON orders(status,expires_at);
CREATE TABLE IF NOT EXISTS transactions (
 id INTEGER PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(id),
 kind TEXT NOT NULL CHECK(kind IN ('PAY','REFUND')), amount NUMERIC NOT NULL CHECK(amount > 0),
 recorded_at TEXT NOT NULL DEFAULT (datetime('now','+8 hours')), UNIQUE(order_id,kind)
);
CREATE INDEX IF NOT EXISTS ledger_time ON transactions(recorded_at);
CREATE TABLE IF NOT EXISTS favorites (
 user_id INTEGER NOT NULL REFERENCES users(id), show_id INTEGER NOT NULL REFERENCES shows(id),
 PRIMARY KEY(user_id,show_id)
);
CREATE VIEW IF NOT EXISTS daily_revenue AS
 SELECT s.show_id,date(t.recorded_at) AS trade_date,
 round(sum(CASE WHEN t.kind='PAY' THEN t.amount ELSE 0 END),2) AS gross,
 round(sum(CASE WHEN t.kind='REFUND' THEN t.amount ELSE 0 END),2) AS refunds,
 round(sum(CASE WHEN t.kind='PAY' THEN t.amount ELSE -t.amount END),2) AS net
 FROM transactions t JOIN orders o ON o.id=t.order_id JOIN seats s ON s.id=o.seat_id
 GROUP BY s.show_id,date(t.recorded_at);
CREATE TRIGGER IF NOT EXISTS order_payment AFTER UPDATE ON orders
 WHEN OLD.status='HELD' AND NEW.status='PAID'
 BEGIN INSERT INTO transactions(order_id,kind,amount) VALUES(NEW.id,'PAY',NEW.amount); END;
CREATE TRIGGER IF NOT EXISTS order_refund AFTER UPDATE ON orders
 WHEN OLD.status='PAID' AND NEW.status='REFUNDED'
 BEGIN INSERT INTO transactions(order_id,kind,amount) VALUES(NEW.id,'REFUND',NEW.amount); END;
COMMIT;
