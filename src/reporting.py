import json
import logging

from datetime import datetime, timezone
from src.config import REPORT_DIR

logger = logging.getLogger(__name__)


def generate_ingestion_report(
    file_hash,
    quality_report,
    schema_report,
    duplicate_report,
    period_report,
    storage_report,
    parquet_report
):

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)

    report = {
        "Pipeline": "FinOpsFlow",
        "Provider": "AWS",
        "Status": "Success",
        "ExecutionTime": now.isoformat(),
        "FileHash": file_hash,
        "DataQuality": quality_report,
        "SchemaComparison": schema_report,
        "DuplicateDetection": duplicate_report,
        "BillingPeriods": period_report.to_dict(
            orient="records"
        ),
        "Storage": storage_report,
        "ParquetExport": parquet_report
    }

    timestamp = now.strftime("%Y%m%d_%H%M%S_%f")

    output_path = (
        REPORT_DIR / f"ingestion_report_{timestamp}.json"
    )

    with open(output_path, "w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            indent=4,
            default=str
        )

    logger.info(f"Ingestion report saved: {output_path}")

    return output_path