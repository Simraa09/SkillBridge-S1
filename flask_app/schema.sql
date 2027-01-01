CREATE DATABASE IF NOT EXISTS skillbridge_flask;


USE skillbridge_flask;

-- 1. Users: Separate Flask student and admin accounts
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100),
    email VARCHAR(255) NOT NULL UNIQUE,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'student') NOT NULL DEFAULT 'student',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Domains: Java, SQL and future domains
CREATE TABLE IF NOT EXISTS domains (
    domain_id INT AUTO_INCREMENT PRIMARY KEY,
    domain_name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 3. Questions: Admin-managed question bank
CREATE TABLE IF NOT EXISTS questions (
    question_id INT AUTO_INCREMENT PRIMARY KEY,
    domain_id INT NOT NULL,
    question_text TEXT NOT NULL,
    option_a VARCHAR(500) NOT NULL,
    option_b VARCHAR(500) NOT NULL,
    option_c VARCHAR(500) NOT NULL,
    option_d VARCHAR(500) NOT NULL,
    correct_option ENUM('A', 'B', 'C', 'D') NOT NULL,
    explanation TEXT,
    difficulty ENUM('Easy', 'Medium', 'Hard') NOT NULL,
    marks INT UNSIGNED NOT NULL DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (domain_id) REFERENCES domains(domain_id)
        ON DELETE RESTRICT,
    INDEX idx_question_domain (domain_id, is_active, difficulty)
) ENGINE=InnoDB;

-- 4. Assessment Configuration: Admin-controlled test settings
CREATE TABLE IF NOT EXISTS assessment_configs (
    config_id INT AUTO_INCREMENT PRIMARY KEY,
    domain_id INT NOT NULL UNIQUE,
    question_count INT UNSIGNED NOT NULL DEFAULT 15,
    easy_count INT UNSIGNED NOT NULL DEFAULT 5,
    medium_count INT UNSIGNED NOT NULL DEFAULT 5,
    hard_count INT UNSIGNED NOT NULL DEFAULT 5,
    time_limit_minutes INT UNSIGNED NOT NULL DEFAULT 30,
    is_active BOOLEAN DEFAULT TRUE,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (domain_id) REFERENCES domains(domain_id)
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 5. Assessment Attempts: Test timing and resume information
CREATE TABLE IF NOT EXISTS assessment_attempts (
    attempt_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    domain_id INT NOT NULL,
    total_questions INT UNSIGNED NOT NULL,
    correct_answers INT UNSIGNED DEFAULT 0,
    wrong_answers INT UNSIGNED DEFAULT 0,
    score_obtained DECIMAL(8,2) DEFAULT 0,
    score_percentage DECIMAL(5,2) DEFAULT 0,
    started_at DATETIME NOT NULL,
    deadline_at DATETIME NOT NULL,
    submitted_at DATETIME NULL,
    current_question_order INT UNSIGNED DEFAULT 1,
    attempt_status ENUM('In Progress', 'Completed', 'Expired')
        DEFAULT 'In Progress',
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    FOREIGN KEY (domain_id) REFERENCES domains(domain_id),
    INDEX idx_user_attempts (user_id, attempt_status)
) ENGINE=InnoDB;

-- 6. Attempt Questions: Questions assigned to each test
CREATE TABLE IF NOT EXISTS attempt_questions (
    attempt_question_id INT AUTO_INCREMENT PRIMARY KEY,
    attempt_id INT NOT NULL,
    question_id INT NOT NULL,
    question_order INT UNSIGNED NOT NULL,
    FOREIGN KEY (attempt_id) REFERENCES assessment_attempts(attempt_id),
    FOREIGN KEY (question_id) REFERENCES questions(question_id),
    UNIQUE KEY unique_attempt_question (attempt_id, question_id),
    UNIQUE KEY unique_question_order (attempt_id, question_order)
) ENGINE=InnoDB;

-- 7. Student Responses: Automatically saved answers
CREATE TABLE IF NOT EXISTS student_responses (
    response_id INT AUTO_INCREMENT PRIMARY KEY,
    attempt_id INT NOT NULL,
    question_id INT NOT NULL,
    selected_option ENUM('A', 'B', 'C', 'D') NULL,
    is_correct BOOLEAN NULL,
    marks_obtained DECIMAL(8,2) DEFAULT 0,
    saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (attempt_id) REFERENCES assessment_attempts(attempt_id),
    FOREIGN KEY (question_id) REFERENCES questions(question_id),
    UNIQUE KEY unique_student_response (attempt_id, question_id)
) ENGINE=InnoDB;
