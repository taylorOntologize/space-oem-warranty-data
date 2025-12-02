"""Main CLI application for generating warranty claims data."""

import logging
import os
import random
import sys
import time
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.logging import RichHandler

from constants import (
    DEFAULT_OEM_CUSTOMERS_COUNT,
    DEFAULT_PRODUCTION_BATCHES_COUNT,
    DEFAULT_PARTS_COUNT,
    DEFAULT_SPACECRAFT_MODELS_COUNT,
    DEFAULT_WARRANTY_CLAIMS_COUNT,
)
from csv_writer import generate_statistics, write_csv_files, write_generation_log
from generators import (
    generate_oem_customers,
    generate_parts,
    generate_production_batches,
    generate_spacecraft_models,
    generate_warranty_claims,
)
from llm_client import LLMClient
from validators import validate_all_data

# Load environment variables from .env file
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True)],
)

logger = logging.getLogger(__name__)
app = typer.Typer(
    help="Generate synthetic warranty claims data for spaceship parts manufacturer"
)
console = Console()


@contextmanager
def timed_operation(
    description: str, step: Optional[int] = None, total_steps: Optional[int] = None
):
    """Context manager for timing operations with progress indication."""
    step_info = f" [{step}/{total_steps}]" if step and total_steps else ""
    start_time = time.time()
    console.print(f"[bold cyan]⏱ {description}{step_info}...[/bold cyan]")
    try:
        yield
    finally:
        elapsed = time.time() - start_time
        console.print(
            f"[bold green]✓ {description}{step_info} completed in {elapsed:.2f}s[/bold green]"
        )


def setup_logging(debug: bool = False) -> None:
    """Configure logging level."""
    level = logging.DEBUG if debug else logging.INFO
    logging.getLogger().setLevel(level)
    logger.setLevel(level)


@app.command()
def generate(
    output_dir: str = typer.Option(
        "output",
        "--output-dir",
        "-o",
        help="Directory to write CSV files to",
    ),
    oem_count: int = typer.Option(
        DEFAULT_OEM_CUSTOMERS_COUNT,
        "--oem-count",
        help="Number of OEM customers to generate",
    ),
    models_count: int = typer.Option(
        DEFAULT_SPACECRAFT_MODELS_COUNT,
        "--models-count",
        help="Number of spacecraft models to generate",
    ),
    parts_count: int = typer.Option(
        DEFAULT_PARTS_COUNT,
        "--parts-count",
        help="Number of parts to generate",
    ),
    batches_count: int = typer.Option(
        DEFAULT_PRODUCTION_BATCHES_COUNT,
        "--batches-count",
        help="Number of production batches to generate",
    ),
    claims_count: int = typer.Option(
        DEFAULT_WARRANTY_CLAIMS_COUNT,
        "--claims-count",
        help="Number of warranty claims to generate",
    ),
    seed: Optional[int] = typer.Option(
        None,
        "--seed",
        "-s",
        help="Random seed for reproducible results",
    ),
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key",
        help="Gemini API key (overrides GEMINI_API_KEY env var)",
    ),
    no_llm: bool = typer.Option(
        False,
        "--no-llm",
        help="Skip LLM generation and use fallback text",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Enable debug logging",
    ),
) -> None:
    """
    Generate the full dataset as CSV files.

    This command generates all tables (OEM customers, spacecraft models, parts,
    production batches, and warranty claims) and writes them to CSV files in
    the specified output directory.
    """
    setup_logging(debug)

    try:
        overall_start_time = time.time()

        # Set random seed if provided
        if seed is not None:
            random.seed(seed)
            logger.info(f"Using random seed: {seed}")

        # Initialize LLM client if not disabled
        llm_client = None
        if not no_llm:
            try:
                llm_client = LLMClient(api_key=api_key)
                logger.info("LLM client initialized successfully")
            except Exception as e:
                logger.warning(
                    f"Failed to initialize LLM client: {e}. Continuing without LLM generation."
                )
                llm_client = None
        else:
            logger.info("LLM generation disabled, using fallback text")

        # Track overall progress
        total_steps = 6  # Generation steps + validation + writing

        # Generate data in order (respecting dependencies)
        # Step 1: OEM customers and parts can be generated in parallel (no dependencies)
        with timed_operation(
            "Generating OEM customers and parts", step=1, total_steps=total_steps
        ):
            with ThreadPoolExecutor(max_workers=2) as executor:
                future_oem = executor.submit(
                    generate_oem_customers, oem_count, llm_client
                )
                future_parts = executor.submit(generate_parts, parts_count, llm_client)

                oem_customers = future_oem.result()
                parts = future_parts.result()

        # Step 2: Spacecraft models
        with timed_operation(
            "Generating spacecraft models", step=2, total_steps=total_steps
        ):
            spacecraft_models = generate_spacecraft_models(
                models_count, oem_customers, llm_client
            )

        # Step 3: Production batches
        with timed_operation(
            "Generating production batches", step=3, total_steps=total_steps
        ):
            production_batches = generate_production_batches(
                batches_count, parts, llm_client
            )

        # Step 4: Warranty claims (this is usually the longest)
        with timed_operation(
            "Generating warranty claims", step=4, total_steps=total_steps
        ):
            warranty_claims = generate_warranty_claims(
                claims_count,
                oem_customers,
                spacecraft_models,
                parts,
                production_batches,
                llm_client,
            )

        # Step 5: Validate data
        with timed_operation("Validating data", step=5, total_steps=total_steps):
            is_valid, validation_errors = validate_all_data(
                oem_customers,
                spacecraft_models,
                parts,
                production_batches,
                warranty_claims,
            )

            if not is_valid:
                console.print(
                    f"[bold red]Validation found {len(validation_errors)} errors[/bold red]"
                )
                logger.warning("Data validation failed. Check the report for details.")
            else:
                console.print("[bold green]All validation checks passed![/bold green]")

        # Step 6: Write CSV files and generate statistics
        with timed_operation(
            "Writing CSV files and generating statistics",
            step=6,
            total_steps=total_steps,
        ):
            write_csv_files(
                output_dir,
                oem_customers,
                spacecraft_models,
                parts,
                production_batches,
                warranty_claims,
            )

            api_call_count = llm_client.get_api_call_count() if llm_client else 0
            generate_statistics(
                output_dir,
                oem_customers,
                spacecraft_models,
                parts,
                production_batches,
                warranty_claims,
                api_call_count=api_call_count,
                validation_errors=validation_errors if not is_valid else None,
            )

            # Write generation log
            config = {
                "oem_count": oem_count,
                "models_count": models_count,
                "parts_count": parts_count,
                "batches_count": batches_count,
                "claims_count": claims_count,
                "llm_enabled": llm_client is not None,
                "api_calls": api_call_count,
            }
            write_generation_log(output_dir, seed=seed, config=config)

        # Final summary
        total_time = time.time() - overall_start_time
        console.print("\n[bold green]✓ Data generation complete![/bold green]")
        console.print(f"[bold]Output directory:[/bold] {output_dir}")
        console.print(f"[bold]API calls made:[/bold] {api_call_count}")
        console.print(f"[bold]Total time:[/bold] {total_time:.2f}s")

    except Exception as e:
        logger.exception("Error during data generation")
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)


@app.command()
def generate_incremental(
    claims_count: int = typer.Argument(
        ...,
        help="Number of additional warranty claims to generate",
    ),
    output_dir: str = typer.Option(
        "output",
        "--output-dir",
        "-o",
        help="Directory containing existing CSV files and where to write new data",
    ),
    suffix: str = typer.Option(
        "incremental",
        "--suffix",
        help="Suffix to add to output filenames (e.g., 'incremental' creates 'production_batches_incremental.csv')",
    ),
    seed: Optional[int] = typer.Option(
        None,
        "--seed",
        "-s",
        help="Random seed for reproducible results",
    ),
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key",
        help="Gemini API key (overrides GEMINI_API_KEY env var)",
    ),
    no_llm: bool = typer.Option(
        False,
        "--no-llm",
        help="Skip LLM generation and use fallback text",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Enable debug logging",
    ),
) -> None:
    """
    Generate incremental warranty claims and production batches.

    This command reads existing CSV files, generates additional warranty claims
    (and the corresponding production batches), and writes them to separate CSV files.
    You only need to specify the number of claims - the system will calculate
    how many batches are needed.
    """
    setup_logging(debug)

    try:
        overall_start_time = time.time()

        # Set random seed if provided
        if seed is not None:
            random.seed(seed)
            logger.info(f"Using random seed: {seed}")

        # Read existing CSV files
        console.print(
            f"[bold yellow]Reading existing CSV files from {output_dir}...[/bold yellow]"
        )

        csv_dir = Path(output_dir)
        if not csv_dir.exists():
            console.print(
                f"[bold red]Error: Output directory {output_dir} does not exist[/bold red]"
            )
            sys.exit(1)

        # Read existing data
        oem_path = csv_dir / "oem_customers.csv"
        models_path = csv_dir / "spacecraft_models.csv"
        parts_path = csv_dir / "parts.csv"
        batches_path = csv_dir / "production_batches.csv"
        claims_path = csv_dir / "warranty_claims.csv"

        if not all([oem_path.exists(), models_path.exists(), parts_path.exists()]):
            console.print(
                "[bold red]Error: Required CSV files (oem_customers, spacecraft_models, parts) not found[/bold red]"
            )
            sys.exit(1)

        # Read existing data
        df_oem = pd.read_csv(oem_path)
        df_models = pd.read_csv(models_path)
        df_parts = pd.read_csv(parts_path)

        # Convert NaN to None for optional fields
        df_models["end_service_year"] = df_models["end_service_year"].where(
            pd.notna(df_models["end_service_year"]), None
        )

        # Helper function to convert NaN to None and numpy types to Python types
        def row_to_dict(row):
            """Convert row to dict, replacing NaN/NaT with None and numpy types to Python types."""
            d = row.to_dict()
            # Replace NaN and NaT values with None, and convert numpy types to Python types
            for key, value in d.items():
                if pd.isna(value):
                    d[key] = None
                elif hasattr(value, "item"):  # numpy scalar types have .item() method
                    d[key] = value.item()
                elif isinstance(value, (pd.Timestamp, pd.Timedelta)):
                    d[key] = (
                        value.to_pydatetime()
                        if isinstance(value, pd.Timestamp)
                        else value.to_pytimedelta()
                    )
            return d

        # Convert to model objects
        from models import (
            OEMCustomer,
            Part,
            ProductionBatch,
            SpacecraftModel,
            WarrantyClaim,
        )

        oem_customers = [
            OEMCustomer(**row_to_dict(row)) for _, row in df_oem.iterrows()
        ]
        spacecraft_models = [
            SpacecraftModel(**row_to_dict(row)) for _, row in df_models.iterrows()
        ]
        parts = [Part(**row_to_dict(row)) for _, row in df_parts.iterrows()]

        # Read existing batches and claims to find max IDs and load for validation
        # We read from original files and scan all incremental files to find the highest IDs
        existing_batches = []
        existing_claims = []
        max_batch_id = 0
        max_claim_number = 30000  # Default starting point

        # Read original batches
        if batches_path.exists():
            df_batches = pd.read_csv(batches_path)
            if "production_date" in df_batches.columns:
                df_batches["production_date"] = pd.to_datetime(
                    df_batches["production_date"]
                ).dt.date
            if len(df_batches) > 0:
                max_batch_id = max(max_batch_id, df_batches["batch_id"].max())
                existing_batches.extend(
                    [
                        ProductionBatch(**row_to_dict(row))
                        for _, row in df_batches.iterrows()
                    ]
                )
            logger.info(f"Found {len(df_batches)} batches in original file")

        # Scan all incremental batch files to find max ID
        for inc_file in csv_dir.glob(f"production_batches_{suffix}*.csv"):
            df_inc_batches = pd.read_csv(inc_file)
            if "production_date" in df_inc_batches.columns:
                df_inc_batches["production_date"] = pd.to_datetime(
                    df_inc_batches["production_date"]
                ).dt.date
            if len(df_inc_batches) > 0:
                max_batch_id = max(max_batch_id, df_inc_batches["batch_id"].max())
            logger.info(f"Scanned {inc_file.name} for max batch ID")

        # Convert to Python int to avoid numpy type warnings
        max_batch_id = int(max_batch_id) if max_batch_id > 0 else 0
        logger.info(f"Max batch ID found: {max_batch_id}")

        # Read original claims
        if claims_path.exists():
            df_claims = pd.read_csv(claims_path)
            if "commission_date" in df_claims.columns:
                df_claims["commission_date"] = pd.to_datetime(
                    df_claims["commission_date"]
                ).dt.date
            if "failure_date" in df_claims.columns:
                df_claims["failure_date"] = pd.to_datetime(
                    df_claims["failure_date"]
                ).dt.date
            # Convert NaN to None for optional fields
            df_claims["batch_id"] = df_claims["batch_id"].where(
                pd.notna(df_claims["batch_id"]), None
            )
            if len(df_claims) > 0 and "claim_id" in df_claims.columns:
                # Extract claim numbers from claim_id (format: WC-30001)
                for claim_id in df_claims["claim_id"]:
                    try:
                        num = int(str(claim_id).split("-")[1])
                        max_claim_number = max(max_claim_number, num)
                    except (IndexError, ValueError):
                        pass
                existing_claims.extend(
                    [
                        WarrantyClaim(**row_to_dict(row))
                        for _, row in df_claims.iterrows()
                    ]
                )
            logger.info(f"Found {len(df_claims)} claims in original file")

        # Scan all incremental claim files to find max claim number
        for inc_file in csv_dir.glob(f"warranty_claims_{suffix}*.csv"):
            df_inc_claims = pd.read_csv(inc_file)
            if len(df_inc_claims) > 0 and "claim_id" in df_inc_claims.columns:
                for claim_id in df_inc_claims["claim_id"]:
                    try:
                        num = int(str(claim_id).split("-")[1])
                        max_claim_number = max(max_claim_number, num)
                    except (IndexError, ValueError):
                        pass
            logger.info(f"Scanned {inc_file.name} for max claim number")

        # Convert to Python int to avoid numpy type warnings
        max_claim_number = int(max_claim_number)
        logger.info(f"Max claim number found: {max_claim_number}")

        # Calculate how many batches to generate
        # About 80% of claims reference batches, but we can reuse existing batches
        # Generate approximately 25-30% of claims count as new batches
        batches_to_generate = max(1, int(claims_count * 0.25))
        logger.info(
            f"Generating {batches_to_generate} new batches (for {claims_count} claims, new claims can also reference existing batches)"
        )

        # Initialize LLM client if not disabled
        llm_client = None
        if not no_llm:
            try:
                llm_client = LLMClient(api_key=api_key)
                logger.info("LLM client initialized successfully")
            except Exception as e:
                logger.warning(
                    f"Failed to initialize LLM client: {e}. Continuing without LLM generation."
                )
                llm_client = None
        else:
            logger.info("LLM generation disabled, using fallback text")

        # Generate new production batches
        with timed_operation(f"Generating {batches_to_generate} production batches"):
            new_batches = generate_production_batches(
                batches_to_generate, parts, llm_client
            )

            # Update batch IDs to continue from existing max (ensure Python int)
            for i, batch in enumerate(new_batches, start=1):
                batch.batch_id = int(max_batch_id + i)

        # Combine existing and new batches for claim generation
        all_batches = existing_batches + new_batches

        # Generate new warranty claims
        with timed_operation(f"Generating {claims_count} warranty claims"):
            new_claims = generate_warranty_claims(
                claims_count,
                oem_customers,
                spacecraft_models,
                parts,
                all_batches,  # Use all batches (existing + new)
                llm_client,
            )

            # Update claim IDs to continue from existing max
            for i, claim in enumerate(new_claims, start=1):
                claim.claim_id = f"WC-{max_claim_number + i}"

        # Validate new data
        with timed_operation("Validating new data"):
            # Combine all data for validation
            all_claims = existing_claims + new_claims
            is_valid, validation_errors = validate_all_data(
                oem_customers,
                spacecraft_models,
                parts,
                all_batches,
                all_claims,
            )

            if not is_valid:
                console.print(
                    f"[bold red]Validation found {len(validation_errors)} errors[/bold red]"
                )
                logger.warning("Data validation failed. Check the report for details.")
            else:
                console.print("[bold green]All validation checks passed![/bold green]")

        # Generate unique timestamp suffix for this run
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_suffix = f"{suffix}_{timestamp}"

        # Write new CSV files with unique names (timestamp-based)
        with timed_operation("Writing new CSV files"):
            batches_output_path = csv_dir / f"production_batches_{unique_suffix}.csv"
            claims_output_path = csv_dir / f"warranty_claims_{unique_suffix}.csv"

            # Write batches to new file
            if new_batches:
                df_new_batches = pd.DataFrame([b.model_dump() for b in new_batches])
                df_new_batches.to_csv(batches_output_path, index=False)
                logger.info(
                    f"Created {batches_output_path.name} with {len(new_batches)} batches"
                )

            # Write claims to new file
            if new_claims:
                df_new_claims = pd.DataFrame([c.model_dump() for c in new_claims])
                df_new_claims.to_csv(claims_output_path, index=False)
                logger.info(
                    f"Created {claims_output_path.name} with {len(new_claims)} claims"
                )

            # Generate statistics for new data only
            api_call_count = llm_client.get_api_call_count() if llm_client else 0
            # Create a subdirectory or use suffix for statistics
            stats_dir = csv_dir / f"stats_{suffix}"
            stats_dir.mkdir(exist_ok=True)
            generate_statistics(
                str(stats_dir),
                oem_customers,
                spacecraft_models,
                parts,
                new_batches,  # Only new batches
                new_claims,  # Only new claims
                api_call_count=api_call_count,
                validation_errors=validation_errors if not is_valid else None,
            )

            # Write generation log
            config = {
                "incremental": True,
                "claims_generated": claims_count,
                "batches_generated": batches_to_generate,
                "suffix": suffix,
                "llm_enabled": llm_client is not None,
                "api_calls": api_call_count,
            }
            write_generation_log(str(stats_dir), seed=seed, config=config)

        # Final summary
        total_time = time.time() - overall_start_time
        console.print(
            "\n[bold green]✓ Incremental data generation complete![/bold green]"
        )
        console.print(f"[bold]Output directory:[/bold] {output_dir}")
        console.print(f"[bold]New claims generated:[/bold] {claims_count}")
        console.print(f"[bold]New batches generated:[/bold] {batches_to_generate}")
        console.print(
            f"[bold]Output files:[/bold] production_batches_{unique_suffix}.csv, warranty_claims_{unique_suffix}.csv"
        )
        console.print(f"[bold]API calls made:[/bold] {api_call_count}")
        console.print(f"[bold]Total time:[/bold] {total_time:.2f}s")

    except Exception as e:
        logger.exception("Error during incremental data generation")
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)


@app.command()
def validate(
    data_dir: str = typer.Option(
        "output",
        "--data-dir",
        "-d",
        help="Directory containing CSV files to validate",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Enable debug logging",
    ),
) -> None:
    """
    Validate existing CSV files.

    This command reads CSV files from the specified directory and validates
    them for referential integrity and business rules.
    """
    setup_logging(debug)

    try:
        from models import (
            OEMCustomer,
            Part,
            ProductionBatch,
            SpacecraftModel,
            WarrantyClaim,
        )

        console.print(
            f"[bold yellow]Reading CSV files from {data_dir}...[/bold yellow]"
        )

        # Read CSV files in parallel
        csv_files = [
            ("oem_customers.csv", "df_oem"),
            ("spacecraft_models.csv", "df_models"),
            ("parts.csv", "df_parts"),
            ("production_batches.csv", "df_batches"),
            ("warranty_claims.csv", "df_claims"),
        ]

        def read_csv(filename: str) -> pd.DataFrame:
            """Read a single CSV file."""
            return pd.read_csv(os.path.join(data_dir, filename))

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {
                executor.submit(read_csv, filename): name
                for filename, name in csv_files
            }
            csv_data = {}
            for future in executor.as_completed(futures):
                name = futures[future]
                try:
                    csv_data[name] = future.result()
                except Exception as e:
                    logger.error(f"Failed to read {name}: {e}")
                    raise

        df_oem = csv_data["df_oem"]
        df_models = csv_data["df_models"]
        df_parts = csv_data["df_parts"]
        df_batches = csv_data["df_batches"]
        df_claims = csv_data["df_claims"]

        # Convert date columns
        if "production_date" in df_batches.columns:
            df_batches["production_date"] = pd.to_datetime(
                df_batches["production_date"]
            ).dt.date
        if "commission_date" in df_claims.columns:
            df_claims["commission_date"] = pd.to_datetime(
                df_claims["commission_date"]
            ).dt.date
        if "failure_date" in df_claims.columns:
            df_claims["failure_date"] = pd.to_datetime(
                df_claims["failure_date"]
            ).dt.date

        # Convert NaN to None for optional fields
        df_models["end_service_year"] = df_models["end_service_year"].where(
            pd.notna(df_models["end_service_year"]), None
        )
        df_claims["batch_id"] = df_claims["batch_id"].where(
            pd.notna(df_claims["batch_id"]), None
        )

        # Convert to model objects in parallel
        def convert_to_models(df: pd.DataFrame, model_class: type) -> list:
            """Convert DataFrame rows to model objects."""
            return [model_class(**row.to_dict()) for _, row in df.iterrows()]

        with ThreadPoolExecutor(max_workers=5) as executor:
            future_oem = executor.submit(convert_to_models, df_oem, OEMCustomer)
            future_models = executor.submit(
                convert_to_models, df_models, SpacecraftModel
            )
            future_parts = executor.submit(convert_to_models, df_parts, Part)
            future_batches = executor.submit(
                convert_to_models, df_batches, ProductionBatch
            )
            future_claims = executor.submit(convert_to_models, df_claims, WarrantyClaim)

            oem_customers = future_oem.result()
            spacecraft_models = future_models.result()
            parts = future_parts.result()
            production_batches = future_batches.result()
            warranty_claims = future_claims.result()

        # Validate
        console.print("[bold yellow]Validating data...[/bold yellow]")
        is_valid, validation_errors = validate_all_data(
            oem_customers,
            spacecraft_models,
            parts,
            production_batches,
            warranty_claims,
        )

        if is_valid:
            console.print("[bold green]✓ All validation checks passed![/bold green]")
        else:
            console.print(
                f"[bold red]✗ Validation found {len(validation_errors)} errors[/bold red]"
            )
            for error in validation_errors[:20]:
                console.print(f"  - {error}")
            if len(validation_errors) > 20:
                console.print(f"  ... and {len(validation_errors) - 20} more errors")
            sys.exit(1)

    except FileNotFoundError as e:
        console.print(f"[bold red]Error: CSV file not found: {e}[/bold red]")
        sys.exit(1)
    except Exception as e:
        logger.exception("Error during validation")
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)


if __name__ == "__main__":
    app()
