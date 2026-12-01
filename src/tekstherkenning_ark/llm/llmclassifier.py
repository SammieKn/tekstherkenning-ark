"""Base class voor LLM classificatie modellen."""

from __future__ import annotations

import hashlib
import pickle
from typing import ClassVar, Self, TypeVar

from pydantic import BaseModel

from tekstherkenning_ark import constants
from tekstherkenning_ark.llm.azureopenaillm import AzureOpenAILLM
from tekstherkenning_ark.logger import get_logger

logger = get_logger(__name__)

T_Response = TypeVar("T_Response", bound=BaseModel)


class LLMClassifier(BaseModel):
    """Generieke base class voor modellen die via LLM geclassificeerd worden.

    Subclasses dienen `_systeem_prompt` als ClassVar te definiëren met een
    specifieke prompt voor het betreffende model.

    Attributes
    ----------
    Geen standaard attributen - subclasses definiëren hun eigen velden.
    """

    _systeem_prompt: ClassVar[str]

    @classmethod
    async def classificeer_omschrijving(cls, omschrijving: str, use_cache: bool = True) -> Self:
        """Classificeer een omschrijving naar een instantie van dit model via Azure OpenAI.

        Parameters
        ----------
        omschrijving : str
            De omschrijving tekst om te classificeren.

        Returns
        -------
        Self
            Een instantie van het betreffende model met geëxtraheerde waarden.

        Raises
        ------
        ValueError
            Als de LLM geen geldig resultaat retourneert.
        """

        return await cls.classificeer_model(cls, cls._systeem_prompt, omschrijving, use_cache)

    @classmethod
    async def classificeer_model(
        cls,
        response_model: type[T_Response],
        systeem_prompt: str,
        omschrijving: str,
        use_cache: bool = True,
    ) -> T_Response:
        """Parse an arbitrary Pydantic response model with the legacy Chat Completions transport."""
        hash_key = hashlib.md5(omschrijving.encode()).hexdigest()
        cache_file = constants.CACHE_DIR / f"{response_model.__name__.lower()}_{hash_key}.pkl"

        if cache_file.exists() and use_cache:
            logger.info(f"Loading cached {response_model.__name__} from {cache_file}")
            parsed_result = pickle.loads(cache_file.read_bytes())
        else:
            logger.info(f"Classifying description into {response_model.__name__} via LLM...")

            async with AzureOpenAILLM() as llm:
                response = await llm.client.beta.chat.completions.parse(
                    model=llm.model,
                    messages=[
                        {"role": "system", "content": systeem_prompt},
                        {"role": "user", "content": f"Classificeer de volgende omschrijving:\n\n{omschrijving}"},
                    ],
                    response_format=response_model,
                )

                parsed_result = response.choices[0].message.parsed
                if parsed_result is None:
                    raise ValueError("Kon de omschrijving niet classificeren: geen resultaat ontvangen van LLM")

                cache_file.write_bytes(pickle.dumps(parsed_result))

        return response_model.model_validate(parsed_result)
