"""Data generation functions for warranty claims tables."""

import logging
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from typing import List, Optional

from faker import Faker

from constants import (
    CLAIM_STATUSES,
    COMMISSION_DATE_YEARS_BACK,
    CURRENT_YEAR,
    FAILURE_MODES_BY_CATEGORY,
    FLIGHT_HOURS_MAX,
    FLIGHT_HOURS_MIN,
    HULL_ID_PREFIXES,
    HULL_ID_SEGMENTS,
    LABOR_COST_MAX,
    LABOR_COST_MIN,
    LLM_BATCH_SIZE,
    LLM_MAX_WORKERS,
    MATERIAL_COST_MAX,
    MATERIAL_COST_MIN,
    OEM_NAMES,
    ORBITAL_STATION_PREFIX,
    PART_CATEGORIES,
    PART_NUMBER_PREFIX,
    PRODUCTION_FACILITIES,
    PRODUCTION_YEARS_BACK,
    QUANTITY_PRODUCED_MAX,
    QUANTITY_PRODUCED_MIN,
    REGIONS,
    SERVICE_STATION_PREFIX,
    SHIFT_CODES,
    SHIP_ROLES,
    START_SERVICE_YEAR_MAX,
    START_SERVICE_YEAR_MIN,
)
from llm_client import LLMClient
from models import (
    OEMCustomer,
    Part,
    ProductionBatch,
    SpacecraftModel,
    WarrantyClaim,
)

logger = logging.getLogger(__name__)
fake = Faker()
Faker.seed(42)  # For reproducibility


def generate_oem_customers(
    count: int, llm_client: Optional[LLMClient] = None
) -> List[OEMCustomer]:
    """
    Generate OEM customer data.

    Args:
        count: Number of OEM customers to generate
        llm_client: Optional LLM client for generating descriptions

    Returns:
        List of OEMCustomer objects
    """
    logger.info(f"Generating {count} OEM customers...")
    oems = []

    # Use available OEM names, repeating if necessary
    oem_names = (OEM_NAMES * ((count // len(OEM_NAMES)) + 1))[:count]
    regions = random.choices(REGIONS, k=count)

    # Generate descriptions using LLM if available
    descriptions = []
    if llm_client:
        try:
            # Parallelize LLM calls by batching
            batch_size = LLM_BATCH_SIZE
            all_descriptions = []

            def generate_batch(start_idx: int) -> List[str]:
                """Generate descriptions for a batch of OEMs."""
                end_idx = min(start_idx + batch_size, len(oem_names))
                batch_names = oem_names[start_idx:end_idx]
                try:
                    return llm_client.generate_descriptions(
                        "OEM",
                        batch_names,
                        context="Each OEM should have a brief description of their specialty and reputation in spaceship manufacturing.",
                    )
                except Exception as e:
                    logger.warning(
                        f"Failed to generate batch {start_idx}-{end_idx}: {e}"
                    )
                    return [
                        f"{name} is a leading manufacturer in the {region} region."
                        for name, region in zip(batch_names, regions[start_idx:end_idx])
                    ]

            # Use ThreadPoolExecutor for parallel LLM calls
            with ThreadPoolExecutor(max_workers=LLM_MAX_WORKERS) as executor:
                futures = {
                    executor.submit(generate_batch, i): i
                    for i in range(0, len(oem_names), batch_size)
                }
                batch_results = [None] * len(futures)
                for future in as_completed(futures):
                    idx = futures[future]
                    try:
                        batch_results[idx // batch_size] = future.result()
                    except Exception as e:
                        logger.warning(f"Batch generation failed: {e}")
                        batch_idx = idx // batch_size
                        start_idx = batch_idx * batch_size
                        end_idx = min(start_idx + batch_size, len(oem_names))
                        batch_results[batch_idx] = [
                            f"{name} is a leading manufacturer in the {region} region."
                            for name, region in zip(
                                oem_names[start_idx:end_idx], regions[start_idx:end_idx]
                            )
                        ]

            # Flatten results
            for batch_result in batch_results:
                if batch_result:
                    all_descriptions.extend(batch_result)

            descriptions = all_descriptions[:count]
        except Exception as e:
            logger.warning(
                f"Failed to generate OEM descriptions via LLM: {e}. Using fallback."
            )
            descriptions = [
                f"{name} is a leading manufacturer in the {region} region."
                for name, region in zip(oem_names, regions)
            ]
    else:
        descriptions = [
            f"{name} is a leading manufacturer in the {region} region."
            for name, region in zip(oem_names, regions)
        ]

    for i, (name, region, desc) in enumerate(
        zip(oem_names, regions, descriptions), start=1
    ):
        oems.append(
            OEMCustomer(oem_id=i, oem_name=name, region=region, oem_description=desc)
        )

    logger.info(f"Generated {len(oems)} OEM customers")
    return oems


def generate_spacecraft_models(
    count: int,
    oem_customers: List[OEMCustomer],
    llm_client: Optional[LLMClient] = None,
) -> List[SpacecraftModel]:
    """
    Generate spacecraft model data.

    Args:
        count: Number of spacecraft models to generate
        oem_customers: List of OEM customers to reference
        llm_client: Optional LLM client for generating names and descriptions

    Returns:
        List of SpacecraftModel objects
    """
    logger.info(f"Generating {count} spacecraft models...")
    models = []

    if not oem_customers:
        raise ValueError("Cannot generate spacecraft models without OEM customers")

    # Distribute models across OEMs
    oem_ids = [oem.oem_id for oem in oem_customers]
    model_oem_ids = random.choices(oem_ids, k=count)

    # Generate model names
    model_names = []
    if llm_client:
        try:
            # Generate names efficiently
            model_names = [
                f"{fake.company()} {random.choice(['Mark', 'Class', 'Series', 'Type'])} {random.randint(1, 99)}"
                for _ in range(count)
            ]
        except Exception as e:
            logger.warning(
                f"Failed to generate model names via LLM: {e}. Using fallback."
            )
            model_names = [
                f"{fake.company()} {random.choice(['Mark', 'Class', 'Series'])} {random.randint(1, 99)}"
                for _ in range(count)
            ]
    else:
        model_names = [
            f"{fake.company()} {random.choice(['Mark', 'Class', 'Series'])} {random.randint(1, 99)}"
            for _ in range(count)
        ]

    # Generate descriptions
    descriptions = []
    if llm_client:
        try:
            # Parallelize LLM calls by batching
            batch_size = LLM_BATCH_SIZE
            all_descriptions = []

            def generate_batch(start_idx: int) -> List[str]:
                """Generate descriptions for a batch of models."""
                end_idx = min(start_idx + batch_size, len(model_names))
                batch_names = model_names[start_idx:end_idx]
                try:
                    return llm_client.generate_descriptions(
                        "spacecraft model",
                        batch_names,
                        context="Each model should have technical specifications and capabilities.",
                    )
                except Exception as e:
                    logger.warning(
                        f"Failed to generate batch {start_idx}-{end_idx}: {e}"
                    )
                    return [
                        f"Advanced {role} spacecraft with cutting-edge technology."
                        for role in random.choices(SHIP_ROLES, k=len(batch_names))
                    ]

            # Use ThreadPoolExecutor for parallel LLM calls
            with ThreadPoolExecutor(max_workers=LLM_MAX_WORKERS) as executor:
                futures = {
                    executor.submit(generate_batch, i): i
                    for i in range(0, len(model_names), batch_size)
                }
                batch_results = [None] * len(futures)
                for future in as_completed(futures):
                    idx = futures[future]
                    try:
                        batch_results[idx // batch_size] = future.result()
                    except Exception as e:
                        logger.warning(f"Batch generation failed: {e}")
                        batch_idx = idx // batch_size
                        start_idx = batch_idx * batch_size
                        end_idx = min(start_idx + batch_size, len(model_names))
                        batch_results[batch_idx] = [
                            f"Advanced {role} spacecraft with cutting-edge technology."
                            for role in random.choices(
                                SHIP_ROLES, k=end_idx - start_idx
                            )
                        ]

            # Flatten results
            for batch_result in batch_results:
                if batch_result:
                    all_descriptions.extend(batch_result)

            descriptions = all_descriptions[:count]
        except Exception as e:
            logger.warning(
                f"Failed to generate model descriptions via LLM: {e}. Using fallback."
            )
            descriptions = [
                f"Advanced {role} spacecraft with cutting-edge technology."
                for role in random.choices(SHIP_ROLES, k=count)
            ]
    else:
        roles = random.choices(SHIP_ROLES, k=count)
        descriptions = [
            f"Advanced {role} spacecraft with cutting-edge technology."
            for role in roles
        ]

    roles = random.choices(SHIP_ROLES, k=count)

    for i, (oem_id, model_name, role, desc) in enumerate(
        zip(model_oem_ids, model_names, roles, descriptions), start=1
    ):
        start_year = random.randint(START_SERVICE_YEAR_MIN, START_SERVICE_YEAR_MAX)
        # 70% chance of still being in service
        end_year = (
            None
            if random.random() < 0.7
            else random.randint(start_year + 1, CURRENT_YEAR)
        )

        models.append(
            SpacecraftModel(
                model_id=i,
                oem_id=oem_id,
                model_name=model_name,
                ship_role=role,
                start_service_year=start_year,
                end_service_year=end_year,
                model_description=desc,
            )
        )

    logger.info(f"Generated {len(models)} spacecraft models")
    return models


def generate_parts(count: int, llm_client: Optional[LLMClient] = None) -> List[Part]:
    """
    Generate parts data.

    Args:
        count: Number of parts to generate
        llm_client: Optional LLM client for generating descriptions

    Returns:
        List of Part objects
    """
    logger.info(f"Generating {count} parts...")
    parts = []

    categories = random.choices(PART_CATEGORIES, k=count)

    # Generate part numbers
    part_numbers = []
    for i, category in enumerate(categories, start=1):
        category_code = category.replace(" ", "-").replace("&", "").upper()[:8]
        part_numbers.append(
            f"{PART_NUMBER_PREFIX}{category_code}-{fake.numerify('#####')}-{random.choice(['A', 'B', 'C'])}"
        )

    # Generate descriptions
    descriptions = []
    if llm_client:
        try:
            # Group by category for better descriptions
            category_groups = {}
            for cat, pn in zip(categories, part_numbers):
                if cat not in category_groups:
                    category_groups[cat] = []
                category_groups[cat].append(pn)

            def generate_category_descriptions(cat: str, pns: List[str]) -> List[str]:
                """Generate descriptions for a category."""
                try:
                    # Use larger batch size instead of limiting to 10
                    cat_descriptions = llm_client.generate_descriptions(
                        "spaceship part",
                        pns[: min(len(pns), LLM_BATCH_SIZE)],
                        context=f"This is a {cat} component. Include technical specifications.",
                    )
                    # Extend if needed
                    if len(cat_descriptions) < len(pns):
                        cat_descriptions.extend(
                            [
                                cat_descriptions[i % len(cat_descriptions)]
                                for i in range(len(cat_descriptions), len(pns))
                            ]
                        )
                    return cat_descriptions
                except Exception as e:
                    logger.warning(f"Failed to generate descriptions for {cat}: {e}")
                    return [f"High-quality {cat} component."] * len(pns)

            # Parallelize category description generation
            with ThreadPoolExecutor(
                max_workers=min(LLM_MAX_WORKERS, len(category_groups))
            ) as executor:
                futures = {
                    executor.submit(generate_category_descriptions, cat, pns): (
                        cat,
                        pns,
                    )
                    for cat, pns in category_groups.items()
                }
                category_results = {}
                for future in as_completed(futures):
                    cat, pns = futures[future]
                    try:
                        category_results[cat] = future.result()
                    except Exception as e:
                        logger.warning(f"Category generation failed for {cat}: {e}")
                        category_results[cat] = [
                            f"High-quality {cat} component."
                        ] * len(pns)

            # Reorder to match original order
            desc_map = {}
            for cat, pns in category_groups.items():
                cat_descriptions = category_results.get(
                    cat, [f"High-quality {cat} component."] * len(pns)
                )
                for pn, desc in zip(pns, cat_descriptions):
                    desc_map[(cat, pn)] = desc

            descriptions = [
                desc_map.get((cat, pn), f"High-quality {cat} component.")
                for cat, pn in zip(categories, part_numbers)
            ]
        except Exception as e:
            logger.warning(
                f"Failed to generate part descriptions via LLM: {e}. Using fallback."
            )
            descriptions = [
                f"High-quality {cat} component with standard specifications."
                for cat in categories
            ]
    else:
        descriptions = [
            f"High-quality {cat} component with standard specifications."
            for cat in categories
        ]

    for i, (part_number, category, desc) in enumerate(
        zip(part_numbers, categories, descriptions), start=1
    ):
        parts.append(
            Part(
                part_id=i,
                part_number=part_number,
                part_category=category,
                part_description=desc,
            )
        )

    logger.info(f"Generated {len(parts)} parts")
    return parts


def generate_production_batches(
    count: int,
    parts: List[Part],
    llm_client: Optional[LLMClient] = None,
) -> List[ProductionBatch]:
    """
    Generate production batch data.

    Args:
        count: Number of production batches to generate
        parts: List of parts to reference
        llm_client: Optional LLM client for generating quality notes

    Returns:
        List of ProductionBatch objects
    """
    logger.info(f"Generating {count} production batches...")
    batches = []

    if not parts:
        raise ValueError("Cannot generate production batches without parts")

    part_ids = [part.part_id for part in parts]
    batch_part_ids = random.choices(part_ids, k=count)

    facilities = random.choices(PRODUCTION_FACILITIES, k=count)
    shifts = random.choices(SHIFT_CODES, k=count)

    # Generate production dates (within last PRODUCTION_YEARS_BACK years)
    start_date = date.today() - timedelta(days=PRODUCTION_YEARS_BACK * 365)
    production_dates = [
        fake.date_between(start_date=start_date, end_date="today") for _ in range(count)
    ]

    quantities = [
        random.randint(QUANTITY_PRODUCED_MIN, QUANTITY_PRODUCED_MAX)
        for _ in range(count)
    ]

    # Generate quality notes
    quality_notes = []
    if llm_client:
        try:
            # Parallelize quality note generation by batching
            batch_size = LLM_BATCH_SIZE
            all_notes = []

            def generate_batch(start_idx: int) -> List[str]:
                """Generate quality notes for a batch."""
                end_idx = min(start_idx + batch_size, count)
                batch_facilities = facilities[start_idx:end_idx]
                batch_shifts = shifts[start_idx:end_idx]
                batch_count = end_idx - start_idx
                try:
                    return llm_client.generate_quality_notes(
                        batch_facilities[: min(batch_count, 50)],
                        batch_shifts[: min(batch_count, 4)],
                        batch_count,
                    )
                except Exception as e:
                    logger.warning(
                        f"Failed to generate batch {start_idx}-{end_idx}: {e}"
                    )
                    return [
                        f"Standard quality control checks passed for {facility} {shift} shift."
                        for facility, shift in zip(batch_facilities, batch_shifts)
                    ]

            # Use ThreadPoolExecutor for parallel LLM calls
            with ThreadPoolExecutor(max_workers=LLM_MAX_WORKERS) as executor:
                futures = {
                    executor.submit(generate_batch, i): i
                    for i in range(0, count, batch_size)
                }
                batch_results = [None] * len(futures)
                for future in as_completed(futures):
                    idx = futures[future]
                    try:
                        batch_results[idx // batch_size] = future.result()
                    except Exception as e:
                        logger.warning(f"Batch generation failed: {e}")
                        batch_idx = idx // batch_size
                        start_idx = batch_idx * batch_size
                        end_idx = min(start_idx + batch_size, count)
                        batch_results[batch_idx] = [
                            f"Standard quality control checks passed for {facility} {shift} shift."
                            for facility, shift in zip(
                                facilities[start_idx:end_idx], shifts[start_idx:end_idx]
                            )
                        ]

            # Flatten results
            for batch_result in batch_results:
                if batch_result:
                    all_notes.extend(batch_result)

            quality_notes = all_notes[:count]
        except Exception as e:
            logger.warning(
                f"Failed to generate quality notes via LLM: {e}. Using fallback."
            )
            quality_notes = [
                f"Standard quality control checks passed for {facility} {shift} shift."
                for facility, shift in zip(facilities, shifts)
            ]
    else:
        quality_notes = [
            f"Standard quality control checks passed for {facility} {shift} shift."
            for facility, shift in zip(facilities, shifts)
        ]

    for i, (part_id, facility, prod_date, shift, quantity, notes) in enumerate(
        zip(
            batch_part_ids,
            facilities,
            production_dates,
            shifts,
            quantities,
            quality_notes,
        ),
        start=1,
    ):
        batches.append(
            ProductionBatch(
                batch_id=i,
                part_id=part_id,
                production_facility=facility,
                production_date=prod_date,
                shift_code=shift,
                quantity_produced=quantity,
                quality_notes=notes,
            )
        )

    logger.info(f"Generated {len(batches)} production batches")
    return batches


def generate_warranty_claims(
    count: int,
    oem_customers: List[OEMCustomer],
    spacecraft_models: List[SpacecraftModel],
    parts: List[Part],
    production_batches: List[ProductionBatch],
    llm_client: Optional[LLMClient] = None,
) -> List[WarrantyClaim]:
    """
    Generate warranty claim data.

    Args:
        count: Number of warranty claims to generate
        oem_customers: List of OEM customers
        spacecraft_models: List of spacecraft models
        parts: List of parts
        production_batches: List of production batches
        llm_client: Optional LLM client for generating text content

    Returns:
        List of WarrantyClaim objects
    """
    logger.info(f"Generating {count} warranty claims...")
    claims = []

    if not all([oem_customers, spacecraft_models, parts, production_batches]):
        raise ValueError(
            "Cannot generate warranty claims without all required reference data"
        )

    oem_ids = [oem.oem_id for oem in oem_customers]
    model_ids = [model.model_id for model in spacecraft_models]
    part_ids = [part.part_id for part in parts]
    batch_ids = [batch.batch_id for batch in production_batches]

    # Create lookup dictionaries
    model_lookup = {m.model_id: m for m in spacecraft_models}
    part_lookup = {p.part_id: p for p in parts}
    batch_lookup = {b.batch_id: b for b in production_batches}

    # Generate claim data
    claim_oem_ids = random.choices(oem_ids, k=count)
    claim_model_ids = random.choices(model_ids, k=count)
    claim_part_ids = random.choices(part_ids, k=count)
    # 80% of claims have a batch_id
    claim_batch_ids = [
        random.choice(batch_ids) if random.random() < 0.8 else None
        for _ in range(count)
    ]

    # Generate hull IDs
    hull_ids = []
    for _ in range(count):
        prefix = random.choice(HULL_ID_PREFIXES)
        segment1 = fake.numerify("##")
        segment2 = fake.bothify("?##").upper()
        segment3 = random.choice(HULL_ID_SEGMENTS)
        segment4 = fake.numerify("###")
        hull_ids.append(f"{prefix}{segment1}-{segment2}-{segment3}-{segment4}")

    # Generate dates
    commission_start = date.today() - timedelta(days=COMMISSION_DATE_YEARS_BACK * 365)
    commission_dates = [
        fake.date_between(start_date=commission_start, end_date="today")
        for _ in range(count)
    ]

    # Failure dates should be after commission dates AND batch production dates
    # Optimized: use list comprehension for better performance
    failure_dates = [
        fake.date_between(
            start_date=(
                max(comm_date, batch_lookup[batch_id].production_date)
                if batch_id
                else comm_date
            ),
            end_date="today",
        )
        for comm_date, batch_id in zip(commission_dates, claim_batch_ids)
    ]

    # Service years should match model service years
    # Optimized: use list comprehension for better performance
    spacecraft_service_years = [
        random.randint(
            model.start_service_year,
            model.end_service_year if model.end_service_year else CURRENT_YEAR,
        )
        for model_id in claim_model_ids
        for model in [model_lookup[model_id]]
    ]

    # Failure modes based on part categories
    # Optimized: use list comprehension for better performance
    failure_modes = [
        random.choice(
            FAILURE_MODES_BY_CATEGORY.get(
                part_lookup[part_id].part_category, ["General Failure"]
            )
        )
        for part_id in claim_part_ids
    ]

    # Generate text content using LLM
    customer_complaints = []
    technician_notes_list = []
    resolution_summaries = []

    if llm_client:
        try:
            # Batch generate complaints, notes, and summaries in parallel
            unique_failure_modes = list(set(failure_modes))
            unique_categories = list(
                set([part_lookup[pid].part_category for pid in claim_part_ids])
            )

            def generate_batch_content(
                batch_start: int,
            ) -> tuple[List[str], List[str], List[str]]:
                """Generate complaints, notes, and summaries for a batch."""
                batch_size = min(LLM_BATCH_SIZE, count - batch_start)
                try:
                    batch_complaints = llm_client.generate_customer_complaints(
                        unique_failure_modes, unique_categories, batch_size
                    )
                    batch_notes = llm_client.generate_technician_notes(
                        unique_failure_modes, unique_categories, batch_size
                    )
                    batch_summaries = llm_client.generate_resolution_summaries(
                        CLAIM_STATUSES, unique_failure_modes, batch_size
                    )
                    return (
                        batch_complaints[:batch_size],
                        batch_notes[:batch_size],
                        batch_summaries[:batch_size],
                    )
                except Exception as e:
                    logger.warning(f"Failed to generate batch {batch_start}: {e}")
                    batch_failure_modes = failure_modes[
                        batch_start : batch_start + batch_size
                    ]
                    return (
                        [
                            f"Customer reported {mode.lower()} issue."
                            for mode in batch_failure_modes
                        ],
                        [
                            f"Diagnostic testing confirmed {mode.lower()}."
                            for mode in batch_failure_modes
                        ],
                        ["Claim resolved by replacing affected component."]
                        * batch_size,
                    )

            # Parallelize batch generation with increased workers and batch size
            num_batches = (count + LLM_BATCH_SIZE - 1) // LLM_BATCH_SIZE
            logger.info(
                f"Generating text content in {num_batches} batch(es) using {LLM_MAX_WORKERS} workers..."
            )

            with ThreadPoolExecutor(max_workers=LLM_MAX_WORKERS) as executor:
                futures = {
                    executor.submit(generate_batch_content, i): i
                    for i in range(0, count, LLM_BATCH_SIZE)
                }
                batch_results = [None] * len(futures)
                completed_batches = 0
                for future in as_completed(futures):
                    idx = futures[future]
                    try:
                        batch_results[idx // LLM_BATCH_SIZE] = future.result()
                        completed_batches += 1
                        if num_batches > 1:
                            logger.info(
                                f"Completed batch {completed_batches}/{num_batches} for warranty claims text content"
                            )
                    except Exception as e:
                        logger.warning(f"Batch generation failed: {e}")
                        batch_start = idx
                        batch_size = min(LLM_BATCH_SIZE, count - batch_start)
                        batch_failure_modes = failure_modes[
                            batch_start : batch_start + batch_size
                        ]
                        batch_results[idx // LLM_BATCH_SIZE] = (
                            [
                                f"Customer reported {mode.lower()} issue."
                                for mode in batch_failure_modes
                            ],
                            [
                                f"Diagnostic testing confirmed {mode.lower()}."
                                for mode in batch_failure_modes
                            ],
                            ["Claim resolved by replacing affected component."]
                            * batch_size,
                        )
                        completed_batches += 1

            # Flatten results
            for batch_complaints, batch_notes, batch_summaries in batch_results:
                if batch_complaints:
                    customer_complaints.extend(batch_complaints)
                if batch_notes:
                    technician_notes_list.extend(batch_notes)
                if batch_summaries:
                    resolution_summaries.extend(batch_summaries)
        except Exception as e:
            logger.warning(
                f"Failed to generate text content via LLM: {e}. Using fallback."
            )
            customer_complaints = [
                f"Customer reported {mode.lower()} issue." for mode in failure_modes
            ]
            technician_notes_list = [
                f"Diagnostic testing confirmed {mode.lower()}."
                for mode in failure_modes
            ]
            resolution_summaries = [
                "Claim resolved by replacing affected component." for _ in range(count)
            ]
    else:
        customer_complaints = [
            f"Customer reported {mode.lower()} issue." for mode in failure_modes
        ]
        technician_notes_list = [
            f"Diagnostic testing confirmed {mode.lower()}." for mode in failure_modes
        ]
        resolution_summaries = [
            "Claim resolved by replacing affected component." for _ in range(count)
        ]

    # Claim statuses (majority Approved)
    claim_statuses = random.choices(CLAIM_STATUSES, weights=[70, 15, 15], k=count)

    # Flight hours
    flight_hours = [
        random.randint(FLIGHT_HOURS_MIN, FLIGHT_HOURS_MAX) for _ in range(count)
    ]

    # Costs (0 for rejected claims) - optimized with list comprehension
    labor_costs = [
        0.0
        if status == "Rejected"
        else round(random.uniform(LABOR_COST_MIN, LABOR_COST_MAX), 2)
        for status in claim_statuses
    ]
    material_costs = [
        0.0
        if status == "Rejected"
        else round(random.uniform(MATERIAL_COST_MIN, MATERIAL_COST_MAX), 2)
        for status in claim_statuses
    ]

    # Under warranty (should correlate with claim status) - optimized
    under_warranty_list = [
        random.random() < 0.85 if status == "Approved" else random.random() < 0.3
        for status in claim_statuses
    ]

    # Service station codes - optimized
    service_stations = [
        f"{SERVICE_STATION_PREFIX}{fake.numerify('###')}"
        if random.random() < 0.7
        else f"{ORBITAL_STATION_PREFIX}{fake.numerify('##')}"
        for _ in range(count)
    ]

    # Generate claim IDs
    for i, (
        oem_id,
        model_id,
        part_id,
        batch_id,
        hull_id,
        service_year,
        comm_date,
        fail_date,
        failure_mode,
        complaint,
        tech_notes,
        status,
        flight_hours_val,
        labor_cost,
        material_cost,
        under_warranty,
        service_station,
        resolution,
    ) in enumerate(
        zip(
            claim_oem_ids,
            claim_model_ids,
            claim_part_ids,
            claim_batch_ids,
            hull_ids,
            spacecraft_service_years,
            commission_dates,
            failure_dates,
            failure_modes,
            customer_complaints,
            technician_notes_list,
            claim_statuses,
            flight_hours,
            labor_costs,
            material_costs,
            under_warranty_list,
            service_stations,
            resolution_summaries,
        ),
        start=1,
    ):
        claim_id = f"WC-{30000 + i}"
        claims.append(
            WarrantyClaim(
                claim_id=claim_id,
                oem_id=oem_id,
                model_id=model_id,
                part_id=part_id,
                batch_id=batch_id,
                hull_id=hull_id,
                spacecraft_service_year=service_year,
                commission_date=comm_date,
                failure_date=fail_date,
                failure_mode=failure_mode,
                customer_complaint=complaint,
                technician_notes=tech_notes,
                claim_status=status,
                flight_hours_at_failure=flight_hours_val,
                labor_cost_credits=labor_cost,
                material_cost_credits=material_cost,
                under_warranty=under_warranty,
                service_station_code=service_station,
                resolution_summary=resolution,
            )
        )

    logger.info(f"Generated {len(claims)} warranty claims")
    return claims
