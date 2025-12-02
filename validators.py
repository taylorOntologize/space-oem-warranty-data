"""Validation functions for referential integrity and business rules."""

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List, Tuple

from models import (
    OEMCustomer,
    Part,
    ProductionBatch,
    SpacecraftModel,
    WarrantyClaim,
)

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Exception raised when validation fails."""

    pass


def validate_oem_customers(oem_customers: List[OEMCustomer]) -> Tuple[bool, List[str]]:
    """
    Validate OEM customers data.

    Args:
        oem_customers: List of OEM customers to validate

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []
    oem_ids = set()

    for oem in oem_customers:
        # Check for duplicate OEM IDs
        if oem.oem_id in oem_ids:
            errors.append(f"Duplicate OEM ID: {oem.oem_id}")
        oem_ids.add(oem.oem_id)

        # Check required fields
        if not oem.oem_name:
            errors.append(f"OEM {oem.oem_id} missing name")
        if not oem.region:
            errors.append(f"OEM {oem.oem_id} missing region")

    is_valid = len(errors) == 0
    if not is_valid:
        logger.warning(f"OEM customers validation found {len(errors)} errors")
    return is_valid, errors


def validate_spacecraft_models(
    models: List[SpacecraftModel],
    oem_customers: List[OEMCustomer],
) -> Tuple[bool, List[str]]:
    """
    Validate spacecraft models data.

    Args:
        models: List of spacecraft models to validate
        oem_customers: List of OEM customers for referential integrity check

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []
    oem_ids = {oem.oem_id for oem in oem_customers}
    model_ids = set()

    for model in models:
        # Check for duplicate model IDs
        if model.model_id in model_ids:
            errors.append(f"Duplicate model ID: {model.model_id}")
        model_ids.add(model.model_id)

        # Check referential integrity
        if model.oem_id not in oem_ids:
            errors.append(
                f"Model {model.model_id} references non-existent OEM {model.oem_id}"
            )

        # Check date constraints
        if (
            model.end_service_year is not None
            and model.end_service_year < model.start_service_year
        ):
            errors.append(
                f"Model {model.model_id} has end_service_year ({model.end_service_year}) "
                f"before start_service_year ({model.start_service_year})"
            )

        # Check required fields
        if not model.model_name:
            errors.append(f"Model {model.model_id} missing name")

    is_valid = len(errors) == 0
    if not is_valid:
        logger.warning(f"Spacecraft models validation found {len(errors)} errors")
    return is_valid, errors


def validate_parts(parts: List[Part]) -> Tuple[bool, List[str]]:
    """
    Validate parts data.

    Args:
        parts: List of parts to validate

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []
    part_ids = set()
    part_numbers = set()

    for part in parts:
        # Check for duplicate part IDs
        if part.part_id in part_ids:
            errors.append(f"Duplicate part ID: {part.part_id}")
        part_ids.add(part.part_id)

        # Check for duplicate part numbers
        if part.part_number in part_numbers:
            errors.append(f"Duplicate part number: {part.part_number}")
        part_numbers.add(part.part_number)

        # Check required fields
        if not part.part_number:
            errors.append(f"Part {part.part_id} missing part number")
        if not part.part_category:
            errors.append(f"Part {part.part_id} missing category")

    is_valid = len(errors) == 0
    if not is_valid:
        logger.warning(f"Parts validation found {len(errors)} errors")
    return is_valid, errors


def validate_production_batches(
    batches: List[ProductionBatch],
    parts: List[Part],
) -> Tuple[bool, List[str]]:
    """
    Validate production batches data.

    Args:
        batches: List of production batches to validate
        parts: List of parts for referential integrity check

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []
    part_ids = {part.part_id for part in parts}
    batch_ids = set()

    for batch in batches:
        # Check for duplicate batch IDs
        if batch.batch_id in batch_ids:
            errors.append(f"Duplicate batch ID: {batch.batch_id}")
        batch_ids.add(batch.batch_id)

        # Check referential integrity
        if batch.part_id not in part_ids:
            errors.append(
                f"Batch {batch.batch_id} references non-existent part {batch.part_id}"
            )

        # Check quantity
        if batch.quantity_produced <= 0:
            errors.append(
                f"Batch {batch.batch_id} has invalid quantity: {batch.quantity_produced}"
            )

        # Check required fields
        if not batch.production_facility:
            errors.append(f"Batch {batch.batch_id} missing production facility")

    is_valid = len(errors) == 0
    if not is_valid:
        logger.warning(f"Production batches validation found {len(errors)} errors")
    return is_valid, errors


def validate_warranty_claims(
    claims: List[WarrantyClaim],
    oem_customers: List[OEMCustomer],
    spacecraft_models: List[SpacecraftModel],
    parts: List[Part],
    production_batches: List[ProductionBatch],
) -> Tuple[bool, List[str]]:
    """
    Validate warranty claims data.

    Args:
        claims: List of warranty claims to validate
        oem_customers: List of OEM customers for referential integrity check
        spacecraft_models: List of spacecraft models for referential integrity check
        parts: List of parts for referential integrity check
        production_batches: List of production batches for referential integrity check

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []
    oem_ids = {oem.oem_id for oem in oem_customers}
    model_ids = {model.model_id for model in spacecraft_models}
    part_ids = {part.part_id for part in parts}
    batch_ids = {batch.batch_id for batch in production_batches}

    # Create lookup dictionaries
    model_lookup = {m.model_id: m for m in spacecraft_models}
    part_lookup = {p.part_id: p for p in parts}
    batch_lookup = {b.batch_id: b for b in production_batches}

    claim_ids = set()

    for claim in claims:
        # Check for duplicate claim IDs
        if claim.claim_id in claim_ids:
            errors.append(f"Duplicate claim ID: {claim.claim_id}")
        claim_ids.add(claim.claim_id)

        # Check referential integrity
        if claim.oem_id not in oem_ids:
            errors.append(
                f"Claim {claim.claim_id} references non-existent OEM {claim.oem_id}"
            )

        if claim.model_id not in model_ids:
            errors.append(
                f"Claim {claim.model_id} references non-existent model {claim.model_id}"
            )

        if claim.part_id not in part_ids:
            errors.append(
                f"Claim {claim.claim_id} references non-existent part {claim.part_id}"
            )

        if claim.batch_id is not None and claim.batch_id not in batch_ids:
            errors.append(
                f"Claim {claim.claim_id} references non-existent batch {claim.batch_id}"
            )

        # Check date constraints
        if claim.failure_date < claim.commission_date:
            errors.append(
                f"Claim {claim.claim_id} has failure_date ({claim.failure_date}) "
                f"before commission_date ({claim.commission_date})"
            )

        # Check service year matches model service years
        model = model_lookup.get(claim.model_id)
        if model:
            if claim.spacecraft_service_year < model.start_service_year:
                errors.append(
                    f"Claim {claim.claim_id} has service_year ({claim.spacecraft_service_year}) "
                    f"before model start_service_year ({model.start_service_year})"
                )
            if (
                model.end_service_year
                and claim.spacecraft_service_year > model.end_service_year
            ):
                errors.append(
                    f"Claim {claim.claim_id} has service_year ({claim.spacecraft_service_year}) "
                    f"after model end_service_year ({model.end_service_year})"
                )

        # Check batch production date vs failure date
        if claim.batch_id:
            batch = batch_lookup.get(claim.batch_id)
            if batch and batch.production_date > claim.failure_date:
                errors.append(
                    f"Claim {claim.claim_id} has failure_date ({claim.failure_date}) "
                    f"before batch production_date ({batch.production_date})"
                )

        # Check failure mode matches part category
        part = part_lookup.get(claim.part_id)
        if part:
            from constants import FAILURE_MODES_BY_CATEGORY

            valid_modes = FAILURE_MODES_BY_CATEGORY.get(part.part_category, [])
            if claim.failure_mode not in valid_modes:
                errors.append(
                    f"Claim {claim.claim_id} has failure_mode '{claim.failure_mode}' "
                    f"that doesn't match part category '{part.part_category}'"
                )

        # Check cost constraints
        if claim.claim_status == "Rejected":
            if claim.labor_cost_credits != 0:
                errors.append(
                    f"Claim {claim.claim_id} is Rejected but has labor_cost > 0"
                )
            if claim.material_cost_credits != 0:
                errors.append(
                    f"Claim {claim.claim_id} is Rejected but has material_cost > 0"
                )

        # Check flight hours
        if claim.flight_hours_at_failure < 0:
            errors.append(
                f"Claim {claim.claim_id} has negative flight_hours_at_failure"
            )

        # Check required fields
        if not claim.hull_id:
            errors.append(f"Claim {claim.claim_id} missing hull_id")
        if not claim.failure_mode:
            errors.append(f"Claim {claim.claim_id} missing failure_mode")
        if not claim.claim_status:
            errors.append(f"Claim {claim.claim_id} missing claim_status")

    is_valid = len(errors) == 0
    if not is_valid:
        logger.warning(f"Warranty claims validation found {len(errors)} errors")
    return is_valid, errors


def validate_all_data(
    oem_customers: List[OEMCustomer],
    spacecraft_models: List[SpacecraftModel],
    parts: List[Part],
    production_batches: List[ProductionBatch],
    warranty_claims: List[WarrantyClaim],
) -> Tuple[bool, List[str]]:
    """
    Validate all data tables and their relationships.

    Args:
        oem_customers: List of OEM customers
        spacecraft_models: List of spacecraft models
        parts: List of parts
        production_batches: List of production batches
        warranty_claims: List of warranty claims

    Returns:
        Tuple of (is_valid, list of all error messages)
    """
    logger.info("Validating all data tables...")
    all_errors = []

    # Parallelize independent validations
    with ThreadPoolExecutor(max_workers=4) as executor:
        # Submit independent validations
        future_oem = executor.submit(validate_oem_customers, oem_customers)
        future_parts = executor.submit(validate_parts, parts)
        future_models = executor.submit(
            validate_spacecraft_models, spacecraft_models, oem_customers
        )
        future_batches = executor.submit(
            validate_production_batches, production_batches, parts
        )

        # Wait for independent validations to complete
        is_valid_oem, oem_errors = future_oem.result()
        all_errors.extend(oem_errors)

        is_valid_parts, part_errors = future_parts.result()
        all_errors.extend(part_errors)

        is_valid_models, model_errors = future_models.result()
        all_errors.extend(model_errors)

        is_valid_batches, batch_errors = future_batches.result()
        all_errors.extend(batch_errors)

    # Warranty claims validation depends on all others, so run it after
    is_valid_claims, claim_errors = validate_warranty_claims(
        warranty_claims, oem_customers, spacecraft_models, parts, production_batches
    )
    all_errors.extend(claim_errors)

    is_valid = len(all_errors) == 0
    if is_valid:
        logger.info("All data validation passed")
    else:
        logger.error(f"Data validation found {len(all_errors)} total errors")

    return is_valid, all_errors
