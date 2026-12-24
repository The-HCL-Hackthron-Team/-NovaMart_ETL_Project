CREATE DATABASE IF NOT EXISTS NovaMart_ETL_DB;
USE NovaMart_ETL_DB;

CREATE TABLE IF NOT EXISTS customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    customer_name VARCHAR(100),
    email VARCHAR(150),
    city VARCHAR(60),
    registration_date DATE
);

CREATE TABLE IF NOT EXISTS products (
    product_id VARCHAR(20) PRIMARY KEY,
    product_name VARCHAR(100),
    category VARCHAR(60),
    standard_price DECIMAL(12,2),
    active_flag CHAR(1)
);

CREATE TABLE IF NOT EXISTS stores (
    store_id VARCHAR(20) PRIMARY KEY,
    store_name VARCHAR(100),
    city VARCHAR(60),
    region VARCHAR(60)
);

CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id CHAR(36) PRIMARY KEY,
    batch_name VARCHAR(100),
    status VARCHAR(20),
    start_time DATETIME,
    end_time DATETIME,
    duration_seconds DECIMAL(10,2),
    source_count INT,
    valid_count INT,
    rejected_count INT,
    loaded_count INT,
    inserted_count INT,
    updated_count INT,
    skipped_count INT,
    error_details TEXT
);

CREATE TABLE IF NOT EXISTS sales (
    order_id VARCHAR(30) PRIMARY KEY,
    order_date DATE NOT NULL,
    customer_id VARCHAR(20) NOT NULL,
    product_id VARCHAR(20) NOT NULL,
    store_id VARCHAR(20) NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12,2) NOT NULL CHECK (unit_price > 0),
    discount DECIMAL(12,2) NOT NULL CHECK (discount >= 0),
    gross_amount DECIMAL(14,2) NOT NULL,
    net_sales DECIMAL(14,2) NOT NULL CHECK (net_sales >= 0),
    run_id CHAR(36) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id),
    FOREIGN KEY (store_id) REFERENCES stores(store_id),
    FOREIGN KEY (run_id) REFERENCES etl_run_log(run_id)
);

CREATE TABLE IF NOT EXISTS rejected_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    run_id CHAR(36) NOT NULL,
    order_id VARCHAR(100),
    raw_record TEXT,
    rejection_reason TEXT,
    FOREIGN KEY (run_id) REFERENCES etl_run_log(run_id)
);
