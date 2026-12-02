CREATE TABLE IF NOT EXISTS users (
 id INT AUTO_INCREMENT PRIMARY KEY, username VARCHAR(50) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL, role ENUM('USER','ADMIN') NOT NULL DEFAULT 'USER'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS artists (
 id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS venues (
 id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100) NOT NULL, city VARCHAR(80) NOT NULL,
 UNIQUE(city,name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shows (
 id INT AUTO_INCREMENT PRIMARY KEY, title VARCHAR(120) NOT NULL,
 artist_id INT NOT NULL, venue_id INT NOT NULL, starts_at DATETIME NOT NULL,
 listed BOOLEAN NOT NULL DEFAULT TRUE,
 FOREIGN KEY(artist_id) REFERENCES artists(id), FOREIGN KEY(venue_id) REFERENCES venues(id),
 UNIQUE(venue_id,starts_at), INDEX show_listing(listed,starts_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS tiers (
 show_id INT NOT NULL, code VARCHAR(12) NOT NULL, price DECIMAL(10,2) NOT NULL CHECK(price > 0),
 PRIMARY KEY(show_id,code), FOREIGN KEY(show_id) REFERENCES shows(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS seats (
 id INT AUTO_INCREMENT PRIMARY KEY, show_id INT NOT NULL, tier VARCHAR(12) NOT NULL,
 label VARCHAR(16) NOT NULL, UNIQUE(show_id,label),
 FOREIGN KEY(show_id,tier) REFERENCES tiers(show_id,code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS orders (
 id CHAR(32) PRIMARY KEY, user_id INT NOT NULL, seat_id INT NOT NULL,
 amount DECIMAL(10,2) NOT NULL CHECK(amount > 0),
 status ENUM('HELD','PAID','REFUNDED','EXPIRED') NOT NULL DEFAULT 'HELD',
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, expires_at DATETIME NOT NULL,
 active_seat INT GENERATED ALWAYS AS (CASE WHEN status IN ('HELD','PAID') THEN seat_id END) STORED,
 UNIQUE(active_seat), INDEX user_history(user_id,created_at), INDEX expiry_scan(status,expires_at),
 FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(seat_id) REFERENCES seats(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transactions (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, order_id CHAR(32) NOT NULL,
 kind ENUM('PAY','REFUND') NOT NULL, amount DECIMAL(10,2) NOT NULL CHECK(amount > 0),
 recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(order_id,kind), INDEX ledger_time(recorded_at),
 FOREIGN KEY(order_id) REFERENCES orders(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS favorites (
 user_id INT NOT NULL, show_id INT NOT NULL, PRIMARY KEY(user_id,show_id),
 FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(show_id) REFERENCES shows(id)
) ENGINE=InnoDB;

CREATE OR REPLACE VIEW daily_revenue AS
 SELECT s.show_id, DATE(t.recorded_at) AS trade_date,
 SUM(CASE WHEN t.kind='PAY' THEN t.amount ELSE 0 END) AS gross,
 SUM(CASE WHEN t.kind='REFUND' THEN t.amount ELSE 0 END) AS refunds,
 SUM(CASE WHEN t.kind='PAY' THEN t.amount ELSE -t.amount END) AS net
 FROM transactions t JOIN orders o ON o.id=t.order_id JOIN seats s ON s.id=o.seat_id
 GROUP BY s.show_id, DATE(t.recorded_at);

CREATE TRIGGER order_payment AFTER UPDATE ON orders FOR EACH ROW
 INSERT INTO transactions(order_id,kind,amount)
 SELECT NEW.id,'PAY',NEW.amount WHERE OLD.status='HELD' AND NEW.status='PAID';

CREATE TRIGGER order_refund AFTER UPDATE ON orders FOR EACH ROW
 INSERT INTO transactions(order_id,kind,amount)
 SELECT NEW.id,'REFUND',NEW.amount WHERE OLD.status='PAID' AND NEW.status='REFUNDED';
