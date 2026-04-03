"""PHENOVISTA Claude agent — analysis type detection and result interpretation."""

import json
import logging
from typing import Any

import anthropic

from app.agent.prompts import DETECTION_SYSTEM_PROMPT, INTERPRETATION_SYSTEM_PROMPT
from app.agent.tools import CLAUDE_TOOLS
from app.config import settings

logger = logging.getLogger(__name__)


class PhenovistaAgent:
    """Wrapper around the Anthropic SDK for PHENOVISTA-specific tasks."""

    def __init__(self) -> None:
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = settings.CLAUDE_MODEL
        self.max_tokens = settings.CLAUDE_MAX_TOKENS

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def detect_type(
        self,
        headers: list,
        sample_rows: list,
        n_rows: int,
        n_cols: int,
    ) -> dict:
        """Use Claude to detect analysis type from file metadata.

        Returns a dict with keys:
            analysis_type, confidence, reasoning, detected_traits, warnings
        """
        user_message = (
            f"Column headers: {headers}\n\n"
            f"Sample rows (first {len(sample_rows)}):\n"
            + "\n".join(str(r) for r in sample_rows)
            + f"\n\nTotal rows: {n_rows}, Total columns: {n_cols}"
        )

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=DETECTION_SYSTEM_PROMPT,
                tools=CLAUDE_TOOLS,
                tool_choice={"type": "auto"},
                messages=[{"role": "user", "content": user_message}],
            )

            # Extract the classify_analysis_type tool use block
            for block in response.content:
                if block.type == "tool_use" and block.name == "classify_analysis_type":
                    tool_input: dict[str, Any] = block.input  # type: ignore[union-attr]
                    return {
                        "analysis_type": tool_input.get("analysis_type", "field_trial"),
                        "confidence": float(tool_input.get("confidence", 0.5)),
                        "reasoning": tool_input.get("reasoning", ""),
                        "detected_traits": tool_input.get("detected_traits", []),
                        "warnings": tool_input.get("warnings", []),
                    }

            # Claude responded without calling the tool — fall through to fallback
            logger.warning("Claude did not call classify_analysis_type tool.")

        except anthropic.APIError as exc:
            logger.error("Anthropic API error during detect_type: %s", exc)
        except Exception as exc:
            logger.error("Unexpected error during detect_type: %s", exc)

        # Fallback
        return {
            "analysis_type": "field_trial",
            "confidence": 0.0,
            "reasoning": "Claude detection unavailable; defaulting to field_trial.",
            "detected_traits": [],
            "warnings": ["Analysis type auto-detection failed; please verify the detected type."],
        }

    def interpret(
        self,
        analysis_type: str,
        stats_summary: dict,
        metadata: dict,
    ) -> str:
        """Generate a natural-language interpretation of statistical results.

        Returns the interpretation as a plain string (up to ~500 words).
        Falls back to a generic message on API error.
        """
        user_message = (
            f"Analysis type: {analysis_type}\n\n"
            f"Statistical results (JSON):\n{json.dumps(stats_summary, indent=2, default=str)}\n\n"
            f"Additional metadata:\n{json.dumps(metadata, indent=2, default=str)}\n\n"
            "Please provide a thorough interpretation of these results for a plant breeder, "
            "including a Breeding Recommendations section."
        )

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=INTERPRETATION_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_message}],
            )

            # Concatenate all text blocks
            text_parts: list[str] = []
            for block in response.content:
                if hasattr(block, "text"):
                    text_parts.append(block.text)

            return "\n".join(text_parts).strip()

        except anthropic.APIError as exc:
            logger.error("Anthropic API error during interpret: %s", exc)
        except Exception as exc:
            logger.error("Unexpected error during interpret: %s", exc)

        return (
            f"Interpretation for {analysis_type} analysis could not be generated automatically. "
            "Please review the statistical tables and charts above for your conclusions.\n\n"
            "Breeding Recommendations\n"
            "Review the top-performing genotypes identified in the results table and "
            "consider advancing those that combine high mean performance with acceptable stability."
        )
