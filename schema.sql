CREATE DATABASE IF NOT EXISTS VehicleRentalDB
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE VehicleRentalDB;

CREATE TABLE Customer (
    customer_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(255) NOT NULL,
    licence_no VARCHAR(50) NOT NULL,
    `password` VARCHAR(255) NOT NULL
        COMMENT 'Store a Werkzeug-generated password hash, never plaintext',
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customer_email (email),
    UNIQUE KEY uq_customer_licence_no (licence_no)
) ENGINE=InnoDB
  COMMENT='Registered customers who can make vehicle bookings';

CREATE TABLE Vehicle (
    vehicle_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    registration_no VARCHAR(20) NOT NULL,
    model VARCHAR(100) NOT NULL,
    `type` ENUM('Car', 'Bike', 'Scooter') NOT NULL,
    price_per_day DECIMAL(10, 2) NOT NULL,
    status ENUM('Available', 'Rented', 'Maintenance')
        NOT NULL DEFAULT 'Available',
    PRIMARY KEY (vehicle_id),
    UNIQUE KEY uq_vehicle_registration_no (registration_no),
    CONSTRAINT chk_vehicle_price_nonnegative
        CHECK (price_per_day >= 0)
) ENGINE=InnoDB
  COMMENT='Vehicles available for rental, with daily prices and current status';

CREATE TABLE Booking (
    booking_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    customer_id BIGINT UNSIGNED NOT NULL,
    vehicle_id BIGINT UNSIGNED NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    booking_status ENUM('Pending', 'Confirmed', 'Cancelled', 'Completed')
        NOT NULL DEFAULT 'Pending',
    PRIMARY KEY (booking_id),
    KEY idx_booking_customer (customer_id),
    KEY idx_booking_vehicle_dates (vehicle_id, start_date, end_date),
    CONSTRAINT fk_booking_customer
        FOREIGN KEY (customer_id) REFERENCES Customer (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_booking_vehicle
        FOREIGN KEY (vehicle_id) REFERENCES Vehicle (vehicle_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_booking_dates
        CHECK (start_date < end_date),
    CONSTRAINT chk_booking_total_nonnegative
        CHECK (total_amount >= 0)
) ENGINE=InnoDB
  COMMENT='Reservation of one vehicle by one customer for a date range';

CREATE TABLE Payment (
    payment_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    booking_id BIGINT UNSIGNED NOT NULL,
    amount DECIMAL(10, 2) NOT NULL,
    payment_date DATETIME NULL,
    payment_status ENUM('Paid', 'Pending') NOT NULL DEFAULT 'Pending',
    payment_method VARCHAR(50) NOT NULL,
    PRIMARY KEY (payment_id),
    KEY idx_payment_booking (booking_id),
    CONSTRAINT fk_payment_booking
        FOREIGN KEY (booking_id) REFERENCES Booking (booking_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_payment_amount_nonnegative
        CHECK (amount >= 0)
) ENGINE=InnoDB
  COMMENT='Payments associated with bookings';

CREATE TABLE Rental (
    rental_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    booking_id BIGINT UNSIGNED NOT NULL,
    pickup_date DATE NOT NULL,
    actual_return_date DATE NULL,
    late_fee DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    PRIMARY KEY (rental_id),
    UNIQUE KEY uq_rental_booking (booking_id),
    CONSTRAINT fk_rental_booking
        FOREIGN KEY (booking_id) REFERENCES Booking (booking_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_rental_return_date
        CHECK (actual_return_date IS NULL OR actual_return_date >= pickup_date),
    CONSTRAINT chk_rental_late_fee_nonnegative
        CHECK (late_fee >= 0)
) ENGINE=InnoDB
  COMMENT='Rental period and return details for a confirmed booking';

CREATE TABLE Vehicle_Return (
    return_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    rental_id BIGINT UNSIGNED NOT NULL,
    vehicle_condition VARCHAR(100) NOT NULL,
    remarks TEXT NULL,
    PRIMARY KEY (return_id),
    UNIQUE KEY uq_vehicle_return_rental (rental_id),
    CONSTRAINT fk_vehicle_return_rental
        FOREIGN KEY (rental_id) REFERENCES Rental (rental_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB
  COMMENT='Condition and notes recorded when a rental vehicle is returned';

INSERT INTO Vehicle (registration_no, model, `type`, price_per_day, status)
VALUES
    ('KA01AB1234', 'Swift', 'Car', 1800.00, 'Available'),
    ('KA02CD5678', 'Activa 6G', 'Scooter', 450.00, 'Available'),
    ('KA03EF9012', 'Pulsar 150', 'Bike', 700.00, 'Maintenance');

-- Replace these placeholders with hashes from
-- werkzeug.security.generate_password_hash() before using the accounts.
INSERT INTO Customer (name, phone, email, licence_no, `password`)
VALUES
    ('Asha Rao', '9876543210', 'asha@example.com', 'DL-KA-10001',
     'replace-with-a-werkzeug-generated-password-hash'),
    ('Rohan Das', '9876501234', 'rohan@example.com', 'DL-KA-10002',
     'replace-with-a-werkzeug-generated-password-hash');
