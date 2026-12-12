-- Schema for the winch measurement database (MYSQL_DATABASE, winch_data
-- by default). The MySQL container runs this once, when it starts with an
-- empty data volume; it does not touch an existing database.
--
-- listen_write.py inserts one row per measurement; the cast, calibration
-- and plot pages read them back by winch and time range.
--
-- An existing database gets received_at from the logger when it starts
-- (ensure_received_at_column in listen_write.py).

CREATE TABLE IF NOT EXISTS `winch_data` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `winch_id` int unsigned NOT NULL,   -- wwdb Winch id
  `date_time` datetime NOT NULL,      -- as sent by the winch, on its display's clock
  `received_at` datetime(3) DEFAULT NULL,  -- when the logger received it, on the server's clock
  `payout` double DEFAULT NULL,
  `speed` double DEFAULT NULL,
  `tension` double DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_winch_datetime` (`winch_id`, `date_time`),
  KEY `idx_winch_received` (`winch_id`, `received_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
