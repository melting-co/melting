import logging
from typing import Type, TypeVar

from pydantic import BaseModel

from melting.connectors.openai_client import openai_client
from melting.core.exceptions import SystemOperationException

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)


## to be used when we implement the in-house scraper (i.e. company page crawling)
async def llm_extract(
    content: dict,
    prompt: str,
    response_format: Type[T],
    model: str = "gpt-4o-mini"
) -> T:
    """
    Extract structured data from page content using LLM.

    Uses OpenAI's structured output for reliable JSON parsing.

    Args:
        content: Output from extract_page_content()
        prompt: Extraction instructions
        response_format: Pydantic model defining expected structure
        model: OpenAI model to use

    Returns:
        Structured data matching response_format

    Raises:
        SystemOperationException: If extraction fails

    Example:
        class FundingEvent(BaseModel):
            company_name: str
            amount: str
            date: str

        content = await extract_page_content(page)
        events = await llm_extract(
            content=content,
            prompt="Extract all funding announcements...",
            response_format=FundingEvent
        )
    """
    # Build LLM prompt with page content
    system_prompt = f"""You are a data extraction assistant.
Extract structured information from the provided web page content.

{prompt}

Return only the structured data, nothing else."""

    user_content = f"""URL: {content['url']}
Title: {content['title']}

Content:
{content['text']}
"""

    logger.debug(f"Extracting with LLM (model={model}, length={len(content['text'])} chars)")

    try:
        # Use OpenAI structured output
        response = await openai_client.client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "extraction_result",
                    "schema": response_format.model_json_schema(),
                    "strict": True
                }
            }
        )

        # Parse response into Pydantic model
        result_data = response.choices[0].message.content
        result = response_format.model_validate_json(result_data)

        logger.info("LLM extraction successful")
        return result

    except Exception as e:
        raise SystemOperationException("Failed to extract data from content", e)
