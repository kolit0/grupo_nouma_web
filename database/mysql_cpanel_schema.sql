-- =============================================================================
-- Script Oficial MySQL / MariaDB para cPanel (phpMyAdmin) - HostingSSI
-- Proyecto: Portal Corporativo Grupo Nouma (API Python / CloudLinux Passenger)
-- Nota: La aplicación Python también crea e inicializa estas tablas de forma
-- automática al arrancar, pero este archivo permite importarlas manualmente.
-- =============================================================================

SET NAMES utf8mb4;
SET time_zone = '-04:00';

CREATE TABLE IF NOT EXISTS `noticias` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `slug` VARCHAR(220) NOT NULL UNIQUE,
  `titulo` VARCHAR(255) NOT NULL,
  `resumen` TEXT NOT NULL,
  `contenido` MEDIUMTEXT NOT NULL,
  `categoria` VARCHAR(100) NOT NULL,
  `autor` VARCHAR(150) NOT NULL DEFAULT 'Grupo Nouma',
  `imagen_principal` VARCHAR(255) NOT NULL,
  `destacada` TINYINT(1) NOT NULL DEFAULT 0,
  `estado` VARCHAR(20) NOT NULL DEFAULT 'publicado',
  `fecha_publicacion` DATE NOT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `administradores` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `usuario` VARCHAR(100) NOT NULL UNIQUE,
  `password_hash` VARCHAR(255) NOT NULL,
  `nombre` VARCHAR(150) NOT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `contactos` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `tipo` VARCHAR(40) NOT NULL DEFAULT 'comercial',
  `nombre` VARCHAR(180) NOT NULL,
  `empresa` VARCHAR(180) DEFAULT '',
  `email` VARCHAR(180) NOT NULL,
  `telefono` VARCHAR(80) NOT NULL,
  `area_interes` VARCHAR(120) NOT NULL,
  `mensaje` TEXT NOT NULL,
  `estado` VARCHAR(30) NOT NULL DEFAULT 'nuevo',
  `ip_origen` VARCHAR(64) DEFAULT '',
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

