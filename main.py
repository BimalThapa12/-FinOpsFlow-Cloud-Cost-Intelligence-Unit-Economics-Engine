from src.config import (
    initialize_directories,
    DATABASE_PATH,
    AWS_TABLE
)

from src.database import get_connection


def main():

    print("=" * 50)
    print("FinOpsFlow Pipeline")
    print("=" * 50)

    initialize_directories()

    print("Directories initialized")
    print(f"Database: {DATABASE_PATH}")

    with get_connection() as conn:

        tables = conn.execute(
            "SHOW TABLES"
        ).df()

        print("\nAvailable Tables:")
        print(tables)

        total_records = conn.execute(
            f"SELECT COUNT(*) FROM {AWS_TABLE}"
        ).fetchone()[0]

        print(f"\nTotal AWS Records: {total_records}")

    print("\nDatabase connection closed")
    print("Pipeline initialization successful")


if __name__ == "__main__":
    main()