from openai import AuthenticationError, OpenAI
from src.config.settings import settings
from src.utils.logger import logger

SYSTEM_PROMPT = """
You are an AI assistant that classifies data analysis requests.

Return ONLY one of these values:

average_revenue
top_products
best_region
monthly_revenue
unknown

Rules:

- "average sales"
- "average revenue"
- "mean revenue"
-> average_revenue

- "top products"
- "best selling products"
- "highest revenue products"
-> top_products

- "best region"
- "highest revenue region"
- "top region"
-> best_region

- "monthly revenue"
- "plot monthly revenue"
- "monthly sales"
- "revenue over time"
-> monthly_revenue

If you are not sure:

unknown

Return only the action.
"""

class OpenAIClient:
    """
    Wrapper around the OpenAI API used to classify user requests.
    """

    UNKNOWN_ACTION = "unknown"

    VALID_ACTIONS = frozenset({
        "average_revenue",
        "top_products",
        "best_region",
        "monthly_revenue",
        UNKNOWN_ACTION
    })

    def __init__(self) -> None:
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.chat_model

    def detect_action(self, user_request: str) -> str:
        """
        Detect which analysis action should be executed.

        Args:
            user_request: User natural language question.

        Returns:
            One of the supported actions.

        Raises:
            RuntimeError: If the OpenAI request fails.
        """

        logger.info("Sending request to OpenAI.")

        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=SYSTEM_PROMPT,
                input=user_request
            )
        except AuthenticationError as e:
            logger.error("OpenAI rejected the API key: %s", e)
            raise RuntimeError(
                "The OpenAI API key is not valid. Check OPENAI_API_KEY in the .env file."
            ) from e
        except Exception as e:
            logger.error("OpenAI request failed: %s", e)
            raise RuntimeError("Failed to classify the user request.") from e

        action = response.output_text.strip().strip("`'\".").lower()

        logger.info("Detected action: %s", action)

        if action not in self.VALID_ACTIONS:
            logger.warning("Invalid action returned by OpenAI: %s", action)
            return self.UNKNOWN_ACTION

        return action
