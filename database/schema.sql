-- ============================================================
-- SK3017 课程设计 · 题目一：在线投票与问卷系统
-- MySQL 建库建表脚本（utf8mb4，兼容中文与 emoji）
-- 使用：mysql -u root -p < database/schema.sql
-- ============================================================
CREATE DATABASE IF NOT EXISTS sk3017_survey
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE sk3017_survey;

-- 用户表（问卷创建者）
CREATE TABLE IF NOT EXISTS `user` (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(50)  NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 问卷表
CREATE TABLE IF NOT EXISTS survey (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  uuid        VARCHAR(36)  NOT NULL UNIQUE COMMENT '填写链接标识 /s/<uuid>',
  title       VARCHAR(200) NOT NULL,
  description TEXT,
  deadline    DATETIME NULL COMMENT '为空表示不限时',
  status      VARCHAR(10) DEFAULT 'open' COMMENT 'open/closed',
  creator_id  INT NOT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_survey_creator FOREIGN KEY (creator_id) REFERENCES `user`(id)
) ENGINE=InnoDB;

-- 题目表
CREATE TABLE IF NOT EXISTS question (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  survey_id  INT NOT NULL,
  qtype      VARCHAR(10) NOT NULL COMMENT 'single/multiple/text',
  title      VARCHAR(300) NOT NULL,
  required   TINYINT(1) DEFAULT 1,
  sort_order INT DEFAULT 0,
  CONSTRAINT fk_question_survey FOREIGN KEY (survey_id) REFERENCES survey(id)
) ENGINE=InnoDB;

-- 选项表（选择题）
CREATE TABLE IF NOT EXISTS `option` (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  question_id INT NOT NULL,
  content     VARCHAR(200) NOT NULL,
  sort_order  INT DEFAULT 0,
  CONSTRAINT fk_option_question FOREIGN KEY (question_id) REFERENCES question(id)
) ENGINE=InnoDB;

-- 提交表：一次完整填写；(survey_id, submitter_key) 唯一 => 防重复提交
CREATE TABLE IF NOT EXISTS submission (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  survey_id     INT NOT NULL,
  submitter_key VARCHAR(64) NOT NULL COMMENT '浏览器UUID，无JS时为 ip:xxx',
  ip            VARCHAR(45),
  created_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_survey_submitter UNIQUE (survey_id, submitter_key),
  CONSTRAINT fk_submission_survey FOREIGN KEY (survey_id) REFERENCES survey(id)
) ENGINE=InnoDB;

-- 答案明细表：选择题一行一选项；填空题存 text_answer
CREATE TABLE IF NOT EXISTS answer (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  submission_id INT NOT NULL,
  survey_id     INT NOT NULL,
  question_id   INT NOT NULL,
  option_id     INT NULL,
  text_answer   TEXT NULL,
  CONSTRAINT fk_answer_submission FOREIGN KEY (submission_id) REFERENCES submission(id),
  CONSTRAINT fk_answer_survey     FOREIGN KEY (survey_id)     REFERENCES survey(id),
  CONSTRAINT fk_answer_question   FOREIGN KEY (question_id)   REFERENCES question(id),
  CONSTRAINT fk_answer_option     FOREIGN KEY (option_id)     REFERENCES `option`(id),
  INDEX idx_answer_question (question_id),
  INDEX idx_answer_option (option_id)
) ENGINE=InnoDB;