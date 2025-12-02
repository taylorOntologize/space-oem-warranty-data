"""LLM client for Gemini API integration with retry logic and caching."""

import logging
import os
import textwrap
from typing import List, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from constants import (
    GEMINI_MODEL,
    GEMINI_TEMPERATURE,
    GEMINI_THINKING_BUDGET_COMPLEX,
    GEMINI_THINKING_BUDGET_SIMPLE,
    MAX_RETRY_ATTEMPTS,
    RETRY_WAIT_MAX,
    RETRY_WAIT_MIN,
)
from models import (
    ComplaintBatch,
    DescriptionBatch,
    QualityNotesBatch,
    ResolutionSummaryBatch,
    TechnicianNotesBatch,
)

# Load environment variables from .env file
load_dotenv()

logger = logging.getLogger(__name__)

# Global cache for LLM responses
_llm_cache: dict[str, str] = {}


class LLMClient:
    """Client for interacting with Google Gemini API."""

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the LLM client.

        Args:
            api_key: Gemini API key. If None, reads from GEMINI_API_KEY env var.
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Gemini API key not provided. Set GEMINI_API_KEY in .env file, "
                "as an environment variable, or pass api_key parameter."
            )
        self.client = genai.Client(api_key=self.api_key)
        self.api_call_count = 0

    @retry(
        stop=stop_after_attempt(MAX_RETRY_ATTEMPTS),
        wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, Exception)),
    )
    def _generate_content(
        self,
        prompt: str,
        response_schema: type,
        thinking_budget: int = GEMINI_THINKING_BUDGET_SIMPLE,
        cache_key: Optional[str] = None,
    ) -> str:
        """
        Generate content using Gemini API with retry logic.

        Args:
            prompt: The prompt to send to the API
            response_schema: Pydantic model for structured output
            thinking_budget: Thinking budget for the model
            cache_key: Optional cache key to avoid duplicate API calls

        Returns:
            JSON string response from the API
        """
        # Check cache first
        if cache_key and cache_key in _llm_cache:
            logger.debug(f"Cache hit for key: {cache_key}")
            return _llm_cache[cache_key]

        try:
            self.api_call_count += 1
            logger.info(
                f"Making API call #{self.api_call_count} to Gemini (thinking_budget={thinking_budget})"
            )

            response = self.client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=response_schema,
                    temperature=GEMINI_TEMPERATURE,
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=thinking_budget
                    ),
                ),
            )

            result = response.text

            # Cache the result
            if cache_key:
                _llm_cache[cache_key] = result
                logger.debug(f"Cached response for key: {cache_key}")

            return result

        except Exception as e:
            logger.error(f"Error calling Gemini API: {e}")
            raise

    def generate_customer_complaints(
        self,
        failure_modes: List[str],
        part_categories: List[str],
        count: int,
    ) -> List[str]:
        """
        Generate realistic customer complaints using Gemini API.

        Args:
            failure_modes: List of failure modes to incorporate
            part_categories: List of part categories to incorporate
            count: Number of complaints to generate

        Returns:
            List of complaint strings
        """
        prompt = textwrap.dedent(f"""\
            Generate {count} realistic customer complaints for spaceship warranty claims.
            Each complaint should:
            - Sound like a real customer describing a problem
            - Match one of these failure modes: {", ".join(failure_modes[:5])}
            - Be relevant to these part categories: {", ".join(part_categories[:5])}
            - Range from technical to layperson descriptions
            - Include frustration, confusion, or concern as appropriate
            - Be 1-3 sentences long

            Return as a JSON object with a 'complaints' array containing the text complaints.\
        """)

        # Cache for batches up to 20 items (increased from 5)
        cache_key = f"complaints_{hash(prompt)}" if count <= 20 else None
        response_text = self._generate_content(
            prompt,
            ComplaintBatch,
            thinking_budget=GEMINI_THINKING_BUDGET_SIMPLE,
            cache_key=cache_key,
        )
        batch = ComplaintBatch.model_validate_json(response_text)
        return batch.complaints[:count]

    def generate_technician_notes(
        self,
        failure_modes: List[str],
        part_categories: List[str],
        count: int,
    ) -> List[str]:
        """
        Generate realistic technician diagnostic notes using Gemini API.

        Args:
            failure_modes: List of failure modes to incorporate
            part_categories: List of part categories to incorporate
            count: Number of notes to generate

        Returns:
            List of technician note strings
        """
        prompt = textwrap.dedent(f"""\
            Generate {count} realistic technician diagnostic notes for spaceship warranty claims.
            Each note should:
            - Sound like a professional service technician's diagnostic report
            - Reference one of these failure modes: {", ".join(failure_modes[:5])}
            - Be relevant to these part categories: {", ".join(part_categories[:5])}
            - Include technical terminology and diagnostic observations
            - Be 2-4 sentences long
            - Mention specific tests, measurements, or observations

            Return as a JSON object with a 'notes' array containing the diagnostic notes.\
        """)

        # Cache for batches up to 20 items (increased from 5)
        cache_key = f"technician_{hash(prompt)}" if count <= 20 else None
        response_text = self._generate_content(
            prompt,
            TechnicianNotesBatch,
            thinking_budget=GEMINI_THINKING_BUDGET_SIMPLE,
            cache_key=cache_key,
        )
        batch = TechnicianNotesBatch.model_validate_json(response_text)
        return batch.notes[:count]

    def generate_descriptions(
        self,
        item_type: str,
        item_names: List[str],
        context: Optional[str] = None,
    ) -> List[str]:
        """
        Generate technical descriptions using Gemini API.

        Args:
            item_type: Type of item (e.g., "part", "spacecraft model", "OEM")
            item_names: List of item names to generate descriptions for
            context: Optional context to guide generation

        Returns:
            List of description strings
        """
        context_text = f"\n{context}" if context else ""
        prompt = textwrap.dedent(f"""\
            Generate {len(item_names)} realistic technical descriptions for {item_type}s in a sci-fi universe.
            Items: {", ".join(item_names[:10])}{context_text}
            Each description should:
            - Be technically detailed but accessible
            - Include specifications and capabilities
            - Sound like professional technical documentation
            - Be 2-3 sentences long

            Return as a JSON object with a 'descriptions' array containing the descriptions.\
        """)

        # Cache for batches up to 20 items (increased from 5)
        cache_key = (
            f"desc_{item_type}_{hash(''.join(item_names[:10]))}"
            if len(item_names) <= 20
            else None
        )
        response_text = self._generate_content(
            prompt,
            DescriptionBatch,
            thinking_budget=GEMINI_THINKING_BUDGET_COMPLEX,
            cache_key=cache_key,
        )
        batch = DescriptionBatch.model_validate_json(response_text)
        return batch.descriptions[: len(item_names)]

    def generate_quality_notes(
        self,
        production_facilities: List[str],
        shift_codes: List[str],
        count: int,
    ) -> List[str]:
        """
        Generate production quality control notes using Gemini API.

        Args:
            production_facilities: List of production facilities
            shift_codes: List of shift codes
            count: Number of notes to generate

        Returns:
            List of quality note strings
        """
        prompt = textwrap.dedent(f"""\
            Generate {count} realistic production quality control notes for spaceship parts manufacturing.
            Facilities: {", ".join(production_facilities[:5])}
            Shifts: {", ".join(shift_codes)}
            Each note should:
            - Sound like a quality control inspector's report
            - Mention specific quality checks performed
            - Include pass/fail criteria and results
            - Be 1-2 sentences long
            - Reference production standards and specifications

            Return as a JSON object with a 'notes' array containing the quality notes.\
        """)

        # Cache for batches up to 20 items (increased from 5)
        cache_key = f"quality_{hash(prompt)}" if count <= 20 else None
        response_text = self._generate_content(
            prompt,
            QualityNotesBatch,
            thinking_budget=GEMINI_THINKING_BUDGET_SIMPLE,
            cache_key=cache_key,
        )
        batch = QualityNotesBatch.model_validate_json(response_text)
        return batch.notes[:count]

    def generate_resolution_summaries(
        self,
        claim_statuses: List[str],
        failure_modes: List[str],
        count: int,
    ) -> List[str]:
        """
        Generate resolution summaries using Gemini API.

        Args:
            claim_statuses: List of claim statuses
            failure_modes: List of failure modes
            count: Number of summaries to generate

        Returns:
            List of resolution summary strings
        """
        prompt = textwrap.dedent(f"""\
            Generate {count} realistic resolution summaries for warranty claims.
            Statuses: {", ".join(claim_statuses)}
            Failure modes: {", ".join(failure_modes[:5])}
            Each summary should:
            - Describe how the warranty claim was resolved
            - Match the claim status (approved/rejected/pending)
            - Reference the failure mode and repair actions taken
            - Be 1-2 sentences long

            Return as a JSON object with a 'summaries' array containing the resolution summaries.\
        """)

        # Cache for batches up to 20 items (increased from 5)
        cache_key = f"resolution_{hash(prompt)}" if count <= 20 else None
        response_text = self._generate_content(
            prompt,
            ResolutionSummaryBatch,
            thinking_budget=GEMINI_THINKING_BUDGET_SIMPLE,
            cache_key=cache_key,
        )
        batch = ResolutionSummaryBatch.model_validate_json(response_text)
        return batch.summaries[:count]

    def get_api_call_count(self) -> int:
        """Get the total number of API calls made."""
        return self.api_call_count

    def clear_cache(self) -> None:
        """Clear the LLM response cache."""
        global _llm_cache
        _llm_cache.clear()
        logger.info("LLM cache cleared")
