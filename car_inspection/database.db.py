import sqlite3
from datetime import datetime

def init_database():
    # Database connection
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    # Create customers table
    c.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Create orders table - PAYMENT_ID COLUMN ADD KAREN
    c.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vin TEXT NOT NULL,
            package TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT DEFAULT 'pending',
            customer_id INTEGER NOT NULL,
            payment_id TEXT,  -- YEH NAYA COLUMN ADD KAREN
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            paid_at TIMESTAMP,
            completed_at TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers (id)
        )
    ''')

    # Create reports table
    c.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            report_data TEXT,
            generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders (id)
        )
    ''')

    # Insert sample data (optional)
    try:
        # Sample customer
        c.execute(
            "INSERT INTO customers (first_name, last_name, email, phone) VALUES (?, ?, ?, ?)",
            ('John', 'Doe', 'john@example.com', '+1234567890')
        )

        # Sample order - PAYMENT_ID KE SAATH
        c.execute(
            "INSERT INTO orders (vin, package, amount, customer_id, status, payment_id, paid_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ('1HGCM82633A123456', 'premium', 79.99, 1, 'paid', 'sample_payment_id', datetime.now())
        )

        # Sample report
        sample_report = """{
            "vehicle_info": {
                "make": "Toyota",
                "model": "Camry",
                "year": "2020",
                "vin": "1HGCM82633A123456"
            },
            "accident_history": [
                {
                    "date": "2022-05-15",
                    "severity": "Minor",
                    "description": "Rear bumper damage"
                }
            ],
            "ownership_history": [
                {
                    "owner": "John Smith",
                    "purchase_date": "2020-01-10",
                    "sale_date": "2022-08-20"
                }
            ]
        }"""

        c.execute("INSERT INTO reports (order_id, report_data) VALUES (?, ?)", (1, sample_report))
        print("Sample data inserted successfully!")

    except sqlite3.IntegrityError:
        print("Sample data already exists or there was an error.")

    # Commit changes and close connection
    conn.commit()
    conn.close()
    print("Database initialized successfully!")

if __name__ == '__main__':
    init_database()