"""CSV file writing and statistics generation."""

import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import pandas as pd

from models import (
    OEMCustomer,
    Part,
    ProductionBatch,
    SpacecraftModel,
    WarrantyClaim,
)

logger = logging.getLogger(__name__)


def write_csv_files(
    output_dir: str,
    oem_customers: List[OEMCustomer],
    spacecraft_models: List[SpacecraftModel],
    parts: List[Part],
    production_batches: List[ProductionBatch],
    warranty_claims: List[WarrantyClaim],
) -> None:
    """
    Write all data tables to CSV files.

    Args:
        output_dir: Directory to write CSV files to
        oem_customers: List of OEM customers
        spacecraft_models: List of spacecraft models
        parts: List of parts
        production_batches: List of production batches
        warranty_claims: List of warranty claims
    """
    logger.info(f"Writing CSV files to {output_dir}...")

    # Create output directory if it doesn't exist
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    def write_csv_file(data: List, filename: str, data_name: str) -> None:
        """Write a single CSV file."""
        df = pd.DataFrame([item.model_dump() for item in data])
        filepath = os.path.join(output_dir, filename)
        df.to_csv(filepath, index=False)
        logger.info(f"Wrote {len(df)} rows to {filename}")

    # Parallelize CSV file writing
    write_tasks = [
        (oem_customers, "oem_customers.csv", "OEM customers"),
        (spacecraft_models, "spacecraft_models.csv", "spacecraft models"),
        (parts, "parts.csv", "parts"),
        (production_batches, "production_batches.csv", "production batches"),
        (warranty_claims, "warranty_claims.csv", "warranty claims"),
    ]

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(write_csv_file, data, filename, name): (filename, name)
            for data, filename, name in write_tasks
        }
        for future in as_completed(futures):
            filename, name = futures[future]
            try:
                future.result()
            except Exception as e:
                logger.error(f"Failed to write {filename}: {e}")
                raise

    logger.info("All CSV files written successfully")


def generate_statistics(
    output_dir: str,
    oem_customers: List[OEMCustomer],
    spacecraft_models: List[SpacecraftModel],
    parts: List[Part],
    production_batches: List[ProductionBatch],
    warranty_claims: List[WarrantyClaim],
    api_call_count: int = 0,
    validation_errors: Optional[List[str]] = None,
) -> None:
    """
    Generate statistics report about the generated data.

    Args:
        output_dir: Directory to write statistics report to
        oem_customers: List of OEM customers
        spacecraft_models: List of spacecraft models
        parts: List of parts
        production_batches: List of production batches
        warranty_claims: List of warranty claims
        api_call_count: Number of LLM API calls made
        validation_errors: List of validation errors (if any)
    """
    logger.info("Generating statistics report...")

    report_lines = []
    report_lines.append("=" * 80)
    report_lines.append("WARRANTY DATA GENERATION STATISTICS")
    report_lines.append("=" * 80)
    report_lines.append(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append("")

    # Row counts
    report_lines.append("ROW COUNTS:")
    report_lines.append(f"  OEM Customers: {len(oem_customers)}")
    report_lines.append(f"  Spacecraft Models: {len(spacecraft_models)}")
    report_lines.append(f"  Parts: {len(parts)}")
    report_lines.append(f"  Production Batches: {len(production_batches)}")
    report_lines.append(f"  Warranty Claims: {len(warranty_claims)}")
    report_lines.append("")

    # Validation status
    if validation_errors:
        report_lines.append(f"VALIDATION ERRORS: {len(validation_errors)}")
        for error in validation_errors[:20]:  # Show first 20 errors
            report_lines.append(f"  - {error}")
        if len(validation_errors) > 20:
            report_lines.append(f"  ... and {len(validation_errors) - 20} more errors")
    else:
        report_lines.append("VALIDATION: All checks passed")
    report_lines.append("")

    # Warranty claims statistics
    if warranty_claims:
        report_lines.append("WARRANTY CLAIMS STATISTICS:")
        df_claims = pd.DataFrame([claim.model_dump() for claim in warranty_claims])

        # Status distribution
        status_counts = df_claims["claim_status"].value_counts()
        report_lines.append("  Status Distribution:")
        for status, count in status_counts.items():
            pct = (count / len(df_claims)) * 100
            report_lines.append(f"    {status}: {count} ({pct:.1f}%)")

        # Part category distribution
        part_lookup = {p.part_id: p.part_category for p in parts}
        claim_categories = [
            part_lookup.get(c.part_id, "Unknown") for c in warranty_claims
        ]
        category_counts = pd.Series(claim_categories).value_counts()
        report_lines.append("  Part Category Distribution:")
        for category, count in category_counts.head(10).items():
            pct = (count / len(warranty_claims)) * 100
            report_lines.append(f"    {category}: {count} ({pct:.1f}%)")

        # Cost statistics
        report_lines.append("  Cost Statistics:")
        report_lines.append(
            f"    Total Labor Cost: {df_claims['labor_cost_credits'].sum():,.2f} credits"
        )
        report_lines.append(
            f"    Total Material Cost: {df_claims['material_cost_credits'].sum():,.2f} credits"
        )
        report_lines.append(
            f"    Average Labor Cost: {df_claims['labor_cost_credits'].mean():,.2f} credits"
        )
        report_lines.append(
            f"    Average Material Cost: {df_claims['material_cost_credits'].mean():,.2f} credits"
        )

        # Flight hours statistics
        report_lines.append("  Flight Hours Statistics:")
        report_lines.append(f"    Min: {df_claims['flight_hours_at_failure'].min():,}")
        report_lines.append(f"    Max: {df_claims['flight_hours_at_failure'].max():,}")
        report_lines.append(
            f"    Mean: {df_claims['flight_hours_at_failure'].mean():,.0f}"
        )
        report_lines.append(
            f"    Median: {df_claims['flight_hours_at_failure'].median():,.0f}"
        )

        # Under warranty percentage
        under_warranty_pct = (df_claims["under_warranty"].sum() / len(df_claims)) * 100
        report_lines.append(f"    Under Warranty: {under_warranty_pct:.1f}%")
        report_lines.append("")

    # Production batches statistics
    if production_batches:
        report_lines.append("PRODUCTION BATCHES STATISTICS:")
        df_batches = pd.DataFrame([batch.model_dump() for batch in production_batches])
        report_lines.append(
            f"  Total Quantity Produced: {df_batches['quantity_produced'].sum():,}"
        )
        report_lines.append(
            f"  Average Batch Size: {df_batches['quantity_produced'].mean():,.0f}"
        )
        report_lines.append("")

    # LLM API usage
    report_lines.append("LLM API USAGE:")
    report_lines.append(f"  Total API Calls: {api_call_count}")
    report_lines.append("")

    # Write report
    report_path = os.path.join(output_dir, "data_validation_report.txt")
    with open(report_path, "w") as f:
        f.write("\n".join(report_lines))

    logger.info(f"Statistics report written to {report_path}")


def write_generation_log(
    output_dir: str,
    seed: Optional[int] = None,
    config: Optional[dict] = None,
) -> None:
    """
    Write generation log with configuration and parameters.

    Args:
        output_dir: Directory to write log to
        seed: Random seed used (if any)
        config: Configuration dictionary
    """
    log_lines = []
    log_lines.append("=" * 80)
    log_lines.append("DATA GENERATION LOG")
    log_lines.append("=" * 80)
    log_lines.append(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log_lines.append("")

    if seed is not None:
        log_lines.append(f"Random Seed: {seed}")
        log_lines.append("")

    if config:
        log_lines.append("Configuration:")
        for key, value in config.items():
            log_lines.append(f"  {key}: {value}")
        log_lines.append("")

    log_path = os.path.join(output_dir, "generation_log.txt")
    with open(log_path, "w") as f:
        f.write("\n".join(log_lines))

    logger.info(f"Generation log written to {log_path}")
