-- Schema for the winch measurement database (MYSQL_DATABASE, winch_data
-- by default). The MySQL container runs this once, when it starts with an
-- empty data volume; it does not touch an existing database.
--
-- listen_write.py inserts one row per measurement; the cast, calibration
-- and plot pages read them back by winch and time range.

CREATE TABLE IF NOT EXISTS `winch_data` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `winch_id` int unsigned NOT NULL,   -- wwdb Winch id
  `date_time` datetime NOT NULL,      -- as sent by the winch
  `payout` double DEFAULT NULL,
  `speed` double DEFAULT NULL,
  `tension` double DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_winch_datetime` (`winch_id`, `date_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
