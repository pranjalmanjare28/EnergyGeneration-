import mysql.connector

MYSQL_ROOT_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root"
}

DB_NAME = "iot_steps"

def run():
    conn = mysql.connector.connect(**MYSQL_ROOT_CONFIG)
    cur = conn.cursor()

    cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
    cur.execute(f"USE {DB_NAME}")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) UNIQUE,
        password VARCHAR(50),
        role VARCHAR(10) DEFAULT 'user'
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS devices (
        id INT AUTO_INCREMENT PRIMARY KEY,
        device_id VARCHAR(50) UNIQUE,
        device_name VARCHAR(100),
        location VARCHAR(100),
        installed_date DATE,
        status VARCHAR(10) DEFAULT 'active'
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS steps (
        id INT AUTO_INCREMENT PRIMARY KEY,
        device_id VARCHAR(50),
        steps INT,
        time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    INSERT IGNORE INTO users (username,password,role)
    VALUES ('admin','admin','admin')
    """)

    conn.commit()
    cur.close()
    conn.close()

    print("✅ DATABASE READY")

if __name__ == "__main__":
    run()
