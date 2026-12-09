-- MySQL dump 10.13  Distrib 8.4.11, for Linux (aarch64)
--
-- Host: localhost    Database: winch_data
-- ------------------------------------------------------
-- Server version	8.4.11-0ubuntu0.26.04.1

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `winch_1`
--

DROP TABLE IF EXISTS `winch_1`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `winch_1` (
  `idwinch_1` int NOT NULL AUTO_INCREMENT,
  `date_time` datetime DEFAULT NULL,
  `winch` varchar(45) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `payout` int DEFAULT NULL,
  `speed` int DEFAULT NULL,
  `tension` int DEFAULT NULL,
  PRIMARY KEY (`idwinch_1`)
) ENGINE=InnoDB AUTO_INCREMENT=1288149 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `winch_2`
--

DROP TABLE IF EXISTS `winch_2`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `winch_2` (
  `idwinch_2` int NOT NULL AUTO_INCREMENT,
  `date_time` datetime DEFAULT NULL,
  `winch` varchar(45) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `payout` int DEFAULT NULL,
  `speed` int DEFAULT NULL,
  `tension` int DEFAULT NULL,
  PRIMARY KEY (`idwinch_2`)
) ENGINE=InnoDB AUTO_INCREMENT=4407538 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `winch_3`
--

DROP TABLE IF EXISTS `winch_3`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `winch_3` (
  `idwinch_3` int NOT NULL AUTO_INCREMENT,
  `date_time` datetime DEFAULT NULL,
  `winch` varchar(45) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `payout` int DEFAULT NULL,
  `speed` int DEFAULT NULL,
  `tension` int DEFAULT NULL,
  PRIMARY KEY (`idwinch_3`)
) ENGINE=InnoDB AUTO_INCREMENT=58378 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `winch_7`
--

DROP TABLE IF EXISTS `winch_7`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `winch_7` (
  `idwinch_4` int NOT NULL AUTO_INCREMENT,
  `date_time` datetime DEFAULT NULL,
  `winch` varchar(45) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `payout` int DEFAULT NULL,
  `speed` int DEFAULT NULL,
  `tension` int DEFAULT NULL,
  PRIMARY KEY (`idwinch_4`)
) ENGINE=InnoDB AUTO_INCREMENT=4450280 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `winch_data`
--

DROP TABLE IF EXISTS `winch_data`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `winch_data` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `winch_id` int unsigned NOT NULL,
  `date_time` datetime NOT NULL,
  `payout` double DEFAULT NULL,
  `speed` double DEFAULT NULL,
  `tension` double DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_winch_datetime` (`winch_id`,`date_time`)
) ENGINE=InnoDB AUTO_INCREMENT=34 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-09-09 22:33:11
