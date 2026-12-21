from src.database import get_connection

with get_connection() as conn:

    print("\nAVAILABLE TABLES")
    print(conn.execute("SHOW TABLES").df())

    print("\nRECORD COUNTS")
    print(conn.execute("""
        SELECT 'aws_focus' AS TableName,
               COUNT(*) AS TotalRecords
        FROM aws_focus

        UNION ALL

        SELECT 'aws_focus_staging',
               COUNT(*)
        FROM aws_focus_staging

        UNION ALL

        SELECT 'ingestion_history',
               COUNT(*)
        FROM ingestion_history
    """).df().to_string(index=False))

    print("\nINGESTION HISTORY")
    print(conn.execute("""
        SELECT *
        FROM ingestion_history
    """).df().to_string(index=False))