"""
workouts/services.py

Isolates the LLM call from the view so the view stays thin and this
logic is unit-testable without spinning up a request. Uses Claude's
vision capability with a JSON-only system prompt so the response can
be parsed directly.
"""

import base64
import json
import logging

import anthropic
from django.conf import settings

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a nutrition estimation assistant. You will be shown a photo of a meal.
Respond with ONLY a JSON object, no other text, no markdown fences, matching
exactly this schema:

{
  "description": string,   // brief description of what's in the photo
  "calories": integer,
  "protein_g": number,
  "carbs_g": number,
  "fat_g": number,
  "confidence": number      // 0.0-1.0, your confidence in this estimate
}

If the image does not appear to contain food, set all numeric fields to 0
and confidence to 0, and describe what you see instead.
"""


class NutritionAnalysisError(Exception):
    """Raised when the AI call fails or returns an unparseable response."""


def analyze_food_photo(image_bytes: bytes, media_type: str = "image/jpeg") -> dict:
    """
    Sends the image to Claude and returns a dict with keys:
    description, calories, protein_g, carbs_g, fat_g, confidence.
    Raises NutritionAnalysisError on any failure — callers should
    catch this and return a clean 502/400 to the client rather than
    letting a raw API/parsing exception bubble up.
    """
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    encoded = base64.b64encode(image_bytes).decode("utf-8")

    try:
        response = client.messages.create(
            model="claude-sonnet-5",
            max_tokens=500,
            system=_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": encoded,
                            },
                        },
                        {
                            "type": "text",
                            "text": "Analyze this meal photo and return the JSON estimate.",
                        },
                    ],
                }
            ],
        )
    except anthropic.APIError as exc:
        logger.exception("Anthropic API call failed during nutrition analysis")
        raise NutritionAnalysisError("AI service unavailable") from exc

    text_blocks = [block.text for block in response.content if block.type == "text"]
    raw_text = "".join(text_blocks).strip()

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        logger.error("Unparseable AI response for nutrition analysis: %r", raw_text)
        raise NutritionAnalysisError("Could not parse AI response") from exc

    required_keys = {"description", "calories", "protein_g", "carbs_g", "fat_g", "confidence"}
    if not required_keys <= parsed.keys():
        raise NutritionAnalysisError("AI response missing required fields")

    return parsed