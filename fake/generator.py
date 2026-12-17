import argparse
import random
from datetime import datetime, timedelta
from faker import Faker

# Deterministic output so every regeneration produces identical test data
SEED = 42
fake = Faker(["en_NZ", "en_AU", "en_US"])
Faker.seed(SEED)
random.seed(SEED)

# Default Sakila max IDs (safe starting offsets for appending)
START_ADDRESS_ID = 606
START_CUSTOMER_ID = 600
START_RENTAL_ID = 16050
START_PAYMENT_ID = 16050

# Default Sakila valid foreign-key ranges
MAX_CITY_ID = 600
MAX_INVENTORY_ID = 4581
STORE_IDS = [1, 2]
STAFF_IDS = [1, 2]
RENTAL_RATES = ["0.99", "2.99", "4.99"]


def sql_str(value: str) -> str:
    """Escape single quotes using ANSI SQL double-single-quotes."""
    return "'" + value.replace("'", "''") + "'"


def generate_sql(num_customers: int, num_rentals: int, out_path: str) -> None:
    base_now = datetime(2026, 12, 1, 12, 0, 0)
    now_str = sql_str(base_now.strftime("%Y-%m-%d %H:%M:%S"))

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("-- Synthetic Sakila extension data generated via Faker\n")
        f.write("-- Compatible with PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, DB2, SQLite\n\n")

        # 1. Generate Addresses & Customers
        f.write("-- ==========================================\n")
        f.write("-- ADDRESSES & CUSTOMERS\n")
        f.write("-- ==========================================\n")

        customer_create_dates = {}

        for i in range(num_customers):
            addr_id = START_ADDRESS_ID + i
            cust_id = START_CUSTOMER_ID + i

            street = sql_str(fake.street_address())
            district = sql_str(fake.state())
            city_id = random.randint(1, MAX_CITY_ID)
            postal = sql_str(fake.postcode())
            phone = sql_str(fake.numerify("###-###-####"))

            # Insert Address
            f.write(
                f"INSERT INTO address (address_id, address, address2, district, city_id, postal_code, phone, last_update) "
                f"VALUES ({addr_id}, {street}, NULL, {district}, {city_id}, {postal}, {phone}, {now_str});\n"
            )

            # Generate realistic customer profile
            first = fake.first_name()
            last = fake.last_name()
            domain = fake.free_email_domain()
            email = sql_str(f"{first.lower()}.{last.lower()}{cust_id}@{domain}")
            store_id = random.choice(STORE_IDS)
            active = 1 if random.random() > 0.08 else 0  # ~92% active

            # Spread customer creation dates over the last 3 years
            created_dt = base_now - timedelta(days=random.randint(30, 1095))
            customer_create_dates[cust_id] = created_dt
            create_str = sql_str(created_dt.strftime("%Y-%m-%d %H:%M:%S"))

            f.write(
                f"INSERT INTO customer (customer_id, store_id, first_name, last_name, email, address_id, active, create_date, last_update) "
                f"VALUES ({cust_id}, {store_id}, {sql_str(first)}, {sql_str(last)}, {email}, {addr_id}, {active}, {create_str}, {now_str});\n"
            )

        # 2. Generate Rentals & Payments
        f.write("\n-- ==========================================\n")
        f.write("-- RENTALS & PAYMENTS\n")
        f.write("-- ==========================================\n")

        max_cust_id = START_CUSTOMER_ID + num_customers - 1

        for j in range(num_rentals):
            rental_id = START_RENTAL_ID + j
            payment_id = START_PAYMENT_ID + j

            cust_id = random.randint(START_CUSTOMER_ID, max_cust_id)
            inv_id = random.randint(1, MAX_INVENTORY_ID)
            staff_id = random.choice(STAFF_IDS)

            # Ensure rental occurs after the customer's create_date
            cust_created = customer_create_dates[cust_id]
            max_days_since = max(1, (base_now - cust_created).days)
            rental_dt = cust_created + timedelta(
                days=random.randint(0, max_days_since),
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
            )
            rental_str = sql_str(rental_dt.strftime("%Y-%m-%d %H:%M:%S"))

            # 95% returned within 1-10 days, 5% still out (NULL)
            if random.random() > 0.05:
                return_dt = rental_dt + timedelta(days=random.randint(1, 10), hours=random.randint(1, 12))
                return_str = sql_str(return_dt.strftime("%Y-%m-%d %H:%M:%S"))
            else:
                return_str = "NULL"

            f.write(
                f"INSERT INTO rental (rental_id, rental_date, inventory_id, customer_id, return_date, staff_id, last_update) "
                f"VALUES ({rental_id}, {rental_str}, {inv_id}, {cust_id}, {return_str}, {staff_id}, {now_str});\n"
            )

            amount = random.choice(RENTAL_RATES)
            f.write(
                f"INSERT INTO payment (payment_id, customer_id, staff_id, rental_id, amount, payment_date, last_update) "
                f"VALUES ({payment_id}, {cust_id}, {staff_id}, {rental_id}, {amount}, {rental_str}, {now_str});\n"
            )

    print(f"Generated {num_customers} addresses/customers and {num_rentals} rentals/payments -> {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate realistic synthetic Sakila SQL data.")
    parser.add_argument("--customers", type=int, default=5000, help="Number of customers/addresses to generate")
    parser.add_argument("--rentals", type=int, default=25000, help="Number of rentals/payments to generate")
    parser.add_argument("--out", type=str, default="sakila-extra-data.sql", help="Output SQL file path")
    args = parser.parse_args()

    generate_sql(args.customers, args.rentals, args.out)
