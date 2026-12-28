"""Utilities voor LLM-classificatie."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import TypeVar, Union

from openai import (
    APIConnectionError,
    APITimeoutError,
    AzureOpenAI,
    ConflictError,
    InternalServerError,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError, create_model
from tenacity import before_sleep_log, retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from tekstherkenning_ark import constants
from tekstherkenning_ark.logger import get_logger

logger = get_logger(__name__)

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)

_PROMPT_DIR = constants.DATA_DIR / "prompts"
_GEBREK_PROMPT_FILE = _PROMPT_DIR / "gebrek_prompt.md"
_RAKDEEL_PROMPT_FILE = _PROMPT_DIR / "rakdeel_prompt.md"

GEBREK_PROMPT = _GEBREK_PROMPT_FILE.read_text(encoding="utf-8")
RAKDEEL_PROMPT = _RAKDEEL_PROMPT_FILE.read_text(encoding="utf-8")


def create_azure_client() -> AzureOpenAI:
    """Create an Azure OpenAI client for uncached model requests.

    Returns
    -------
    AzureOpenAI
        Configured client for uncached model requests.
    """
    required_settings = {
        "AZURE_OPENAI_KEY": constants.AZURE_OPENAI_KEY,
        "AZURE_OPENAI_ENDPOINT": constants.AZURE_OPENAI_ENDPOINT,
        "AZURE_OPENAI_API_VERSION": constants.AZURE_OPENAI_API_VERSION,
    }
    missing_settings = [name for name, value in required_settings.items() if not value]
    if missing_settings:
        raise ValueError(f"Set the required Azure OpenAI settings: {', '.join(missing_settings)}.")
    return AzureOpenAI(
        api_key=constants.AZURE_OPENAI_KEY,
        azure_endpoint=constants.AZURE_OPENAI_ENDPOINT,
        api_version=constants.AZURE_OPENAI_API_VERSION,
    )


def _collection_of(base: type[BaseModel], name: str = "Collection") -> type[BaseModel]:
    """Return a model with `items: list[A | B | ...]` for all subclasses of `base`."""

    def walk(cls):
        for sub in cls.__subclasses__():
            yield sub
            yield from walk(sub)

    subs = tuple(dict.fromkeys(walk(base)))  # dedupe, keep definition order
    if not subs:
        raise ValueError(f"{base.__name__} has no subclasses")
    return create_model(name, items=(list[Union[subs]], ...))


def extract_list_of_models_from_text(
    parent_class: type[ResponseModel],
    system_prompt: str,
    omschrijving: str,
    client: AzureOpenAI | None = None,
    use_cache: bool = True,
) -> list[ResponseModel]:
    """Extract a list of models from text. The function returns a list of instances of subclasses of `parent_class`.

    E.g., when passing `Gebrek` as parent_class, returns list of `ScheurHout`, `BuikInWand`, etc."""
    CollectionModel = _collection_of(parent_class)
    collection = extract_model_from_text(CollectionModel, system_prompt, omschrijving, client, use_cache)
    return collection.items


@retry(
    retry=retry_if_exception_type(
        (APIConnectionError, APITimeoutError, ConflictError, InternalServerError, RateLimitError)
    ),
    stop=stop_after_attempt(constants.MAX_RETRIES),
    wait=wait_exponential(multiplier=1, min=2, max=60),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
def extract_model_from_text(
    response_format: type[ResponseModel],
    system_prompt: str,
    omschrijving: str,
    client: AzureOpenAI | None = None,
    use_cache: bool = True,
) -> ResponseModel:
    """Classify a user prompt using Azure OpenAI and the requested response format.

    Parameters
    ----------
    response_format : type[ResponseModel]
        Pydantic model used to parse and validate the structured response.
    system_prompt : str
        Full system prompt text.
    omschrijving : str
        Text to classify.
    client : AzureOpenAI, optional
        Existing Azure client; one is created on a cache miss if omitted.
    use_cache : bool, default=True
        Whether to reuse a cached classification result.

    Returns
    -------
    ResponseModel
        Parsed model instance matching `response_format`.

    Raises
    ------
    ValueError
        If the LLM returns no parsed result.

    Notes
    -----
    Cache keys include the response schema as well as the model name and prompts,
    so changing the schema cannot reuse an incompatible cached response.
    """
    response_name = response_format.__name__
    # Schema changes must invalidate cached outputs even when the response model name is unchanged.
    hash_input = json.dumps(
        [response_name, response_format.model_json_schema(), system_prompt, omschrijving],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    hash_key = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()
    cache_file = constants.CACHE_DIR / f"{response_name.lower()}_{hash_key}.json"

    if cache_file.exists() and use_cache:
        logger.info(f"Loading cached {response_name} from {cache_file}")
        cached_result = json.loads(cache_file.read_text(encoding="utf-8"))
        parsed_result = response_format.model_validate(cached_result["output"])
    else:
        logger.info(f"Classifying description into {response_name} via LLM...")

        if not constants.AZURE_MODEL_NAME:
            raise ValueError("Set AZURE_MODEL_NAME before making an Azure OpenAI request.")
        created_client = client is None
        active_client = client if client is not None else create_azure_client()
        input_messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": omschrijving},
        ]
        validation_retry_count = 0
        try:
            while True:
                try:
                    response = active_client.responses.parse(
                        model=constants.AZURE_MODEL_NAME,
                        input=input_messages.copy(),
                        text_format=response_format,
                    )
                    parsed_result = response.output_parsed
                    break
                except ValidationError as error:
                    if validation_retry_count >= constants.MAX_VALIDATION_RETRIES:
                        raise
                    validation_retry_count += 1
                    validation_errors = json.dumps(
                        error.errors(include_input=False),
                        ensure_ascii=False,
                        indent=2,
                        default=str,
                    )
                    input_messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Your previous classification failed validation. Read the errors and do not "
                                f"repeat them:\n{validation_errors}"
                            ),
                        }
                    )

            if parsed_result is None:
                raise ValueError("Kon de omschrijving niet classificeren: geen resultaat ontvangen van LLM")
        finally:
            if created_client:
                active_client.close()

        cache_file.write_text(
            json.dumps(
                {
                    "response_format": response_name,
                    "system_prompt": system_prompt,
                    "user_prompt": omschrijving,
                    "output": parsed_result.model_dump(mode="json"),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    return parsed_result
