-- backend/create_db.sql
-- 一键创建数据库 + 表（MySQL 8+）。
-- 如果你已有库/表，请按需去掉 DROP。

DROP DATABASE IF EXISTS helmet_vest;
CREATE DATABASE helmet_vest DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE helmet_vest;

-- 用户表
DROP TABLE IF EXISTS users;
CREATE TABLE users (
  id INT PRIMARY KEY AUTO_INCREMENT,
  username VARCHAR(64) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(16) NOT NULL DEFAULT 'user',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 训练历史（按你现有查询保留字段，可按需扩展）
DROP TABLE IF EXISTS train_result;
CREATE TABLE train_result (
  id INT PRIMARY KEY AUTO_INCREMENT,
  run_name VARCHAR(128) DEFAULT NULL,
  params_json TEXT DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 检测记录
DROP TABLE IF EXISTS detect_record;
CREATE TABLE detect_record (
  id INT PRIMARY KEY AUTO_INCREMENT,
  image_path VARCHAR(255) NOT NULL,
  raw_path VARCHAR(255) NOT NULL,
  media_type VARCHAR(16) NOT NULL,
  helmet_ok TINYINT NOT NULL,
  vest_ok TINYINT NOT NULL,
  result VARCHAR(16) NOT NULL,
  violation_type VARCHAR(128) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  user_id INT NULL,
  INDEX idx_created_at (created_at),
  INDEX idx_user_id (user_id),
  CONSTRAINT fk_detect_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;
