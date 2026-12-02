"""Base class voor LLM classificatie modellen."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from functools import cache, cached_property
from pathlib import Path
from typing import ClassVar, Self

from openai import (
    APIConnectionError,
    APITimeoutError,
    AzureOpenAI,
    ConflictError,
    InternalServerError,
    RateLimitError,
)
from pydantic import BaseModel
from tenacity import before_sleep_log, retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from tekstherkenning_ark import constants
from tekstherkenning_ark.logger import get_logger

logger = get_logger(__name__)


class LLMClassifier(BaseModel):
    """Generieke base class voor modellen die via LLM geclassificeerd worden.

    Subclasses dienen `system_prompt_path` als ClassVar te definiëren met het
    pad naar een Markdown-promptbestand.

    Attributes
    ----------
    Geen standaard attributen - subclasses definiëren hun eigen velden.
    """

    system_prompt_path: ClassVar[Path]

    @cached_property
    def system_prompt(self) -> str:
        """Load and cache the system prompt for this classifier."""
        return type(self).system_prompt_path.read_text(encoding="utf-8")

    @classmethod
    @cache
    def _prompt_loader(cls) -> Self:
        """Create a reusable instance for loading the class's system prompt."""
        return cls.model_construct()

    @staticmethod
    def _create_azure_client() -> AzureOpenAI:
        """Create the Azure client only when a stage cache misses.

        Returns
        -------
        AzureOpenAI
            Configured client for uncached model requests.
        """
        return AzureOpenAI(
            api_key=os.environ["AZURE_OPENAI_KEY"],
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_version=os.environ["AZURE_OPENAI_API_VERSION"],
        )

    @classmethod
    @retry(
        retry=retry_if_exception_type(
            (APIConnectionError, APITimeoutError, ConflictError, InternalServerError, RateLimitError)
        ),
        stop=stop_after_attempt(constants.MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=60),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def classificeer_omschrijving(
        cls,
        omschrijving: str,
        use_cache: bool = True,
        client: AzureOpenAI | None = None,
    ) -> Self:
        """Classificeer een omschrijving naar een instantie van dit model via Azure OpenAI.

        Parameters
        ----------
        omschrijving : str
            De omschrijving tekst om te classificeren.
        use_cache : bool, default=True
            Of een bestaand classificatieresultaat moet worden hergebruikt.
        client : AzureOpenAI, optional
            Een bestaande Azure client; bij `None` wordt er alleen bij een
            cache-misser een client aangemaakt.

        Returns
        -------
        Self
            Een instantie van het betreffende model met geëxtraheerde waarden.

        Raises
        ------
        ValueError
            Als de LLM geen geldig resultaat retourneert.
        """

        system_prompt = cls._prompt_loader().system_prompt
        hash_input = json.dumps(
            [cls.__name__, system_prompt, omschrijving],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        hash_key = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()
        cache_file = constants.CACHE_DIR / f"{cls.__name__.lower()}_{hash_key}.json"

        if cache_file.exists() and use_cache:
            logger.info(f"Loading cached {cls.__name__} from {cache_file}")
            cached_result = json.loads(cache_file.read_text(encoding="utf-8"))
            parsed_result = cls.model_validate(cached_result["output"])
        else:
            logger.info(f"Classifying description into {cls.__name__} via LLM...")

            created_client = client is None
            active_client = client if client is not None else cls._create_azure_client()
            try:
                response = active_client.responses.parse(
                    model=os.environ["AZURE_MODEL_NAME"],
                    input=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Classificeer de volgende omschrijving:\n\n{omschrijving}"},
                    ],
                    text_format=cls,
                )

                parsed_result = response.output_parsed
                if parsed_result is None:
                    raise ValueError("Kon de omschrijving niet classificeren: geen resultaat ontvangen van LLM")
            finally:
                if created_client:
                    active_client.close()

            cache_file.write_text(
                json.dumps(
                    {
                        "system_prompt_path": str(cls.system_prompt_path),
                        "omschrijving": omschrijving,
                        "output": parsed_result.model_dump(mode="json"),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        return parsed_result
