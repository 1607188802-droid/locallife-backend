CREATE DATABASE IF NOT EXISTS heimadianping CHARACTER SET utf8mb4;
USE heimadianping;

CREATE TABLE IF NOT EXISTS `user` (
    `id` INT PRIMARY KEY AUTO_INCREMENT,
    `phone` VARCHAR(11) NOT NULL UNIQUE,
    `name` VARCHAR(50) DEFAULT '用户',
    `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS `shop` (
    `id` INT PRIMARY KEY AUTO_INCREMENT,
    `name` VARCHAR(100) NOT NULL,
    `type` VARCHAR(50),
    `score` DECIMAL(2,1) DEFAULT 4.0,
    `address` VARCHAR(200),
    `phone` VARCHAR(20)
);

CREATE TABLE IF NOT EXISTS `voucher` (
    `id` INT PRIMARY KEY AUTO_INCREMENT,
    `shop_id` INT NOT NULL,
    `name` VARCHAR(100),
    `price` DECIMAL(10,2),
    `value` DECIMAL(10,2),
    `stock` INT DEFAULT 0,
    `limit_num` INT DEFAULT 1
);

CREATE TABLE IF NOT EXISTS `order` (
    `id` INT PRIMARY KEY AUTO_INCREMENT,
    `user_id` INT NOT NULL,
    `voucher_id` INT NOT NULL,
    `price` DECIMAL(10,2),
    `status` VARCHAR(20) DEFAULT 'pending',
    `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS `blog` (
    `id` INT PRIMARY KEY AUTO_INCREMENT,
    `user_id` INT NOT NULL,
    `title` VARCHAR(200),
    `content` TEXT,
    `images` TEXT,
    `liked` INT DEFAULT 0,
    `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO `shop` (`id`, `name`, `type`, `score`, `address`, `phone`) VALUES
(1, '海底捞火锅', '火锅', 4.8, '朝阳区建国路88号', '010-12345678'),
(2, '星巴克咖啡', '咖啡', 4.5, '朝阳区建国路89号', '010-12345679'),
(3, '麦当劳', '快餐', 4.3, '朝阳区建国路90号', '010-12345680');

INSERT INTO `voucher` (`id`, `shop_id`, `name`, `price`, `value`, `stock`, `limit_num`) VALUES
(1, 1, '海底捞50元代金券', 9.9, 50, 100, 1),
(2, 2, '星巴克买一送一券', 5.0, 35, 50, 1);