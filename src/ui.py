from functools import lru_cache
import gradio as gr
import pandas as pd
from matplotlib.figure import Figure
from src.agent import Agent
from src.data_loader import DataLoader
from src.dataframe_manager import DataFrameManager
from src.llm.openai_client import OpenAIClient
from src.utils.logger import logger

AnalysisOutput = tuple[str, pd.DataFrame | None, Figure | None]

@lru_cache(maxsize=1)
def get_llm_client() -> OpenAIClient:
    """
    Return the OpenAI client shared by all requests, so its HTTP connections
    are reused instead of being opened again for every question.
    """
    return OpenAIClient()

def upload_csv(file_path: str | None) -> tuple[pd.DataFrame | None, str]:
    """
    Load the uploaded CSV file.

    Args:
        file_path: Path of the file uploaded through Gradio.

    Returns:
        The loaded DataFrame (or None) and a status message for the user.
    """

    if not file_path:
        logger.warning("No CSV file uploaded.")
        return None, ""

    try:
        dataframe = DataLoader.load_csv(file_path)
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        logger.error("Failed to load CSV: %s", e)
        return None, f"Could not load the file: {e}"
    except Exception:
        logger.exception("Failed to load CSV.")
        return None, "Could not load the file."

    logger.info("CSV uploaded successfully.")

    # Describing the columns now saves the time on the first question, and the
    # description tells the user what can be asked.
    columns = ", ".join(
        f"`{column['name']}` ({column['type']})"
        for column in DataFrameManager(dataframe).describe_columns()
    )

    return dataframe, f"File loaded: {len(dataframe)} rows. Columns: {columns}"

def analyze_request(dataframe: pd.DataFrame | None, question: str | None) -> AnalysisOutput:
    """
    Analyze the user request.

    Returns:
        The answer message, the result table and the chart.
    """

    if dataframe is None:
        return "Please upload a CSV file first.", None, None

    if not question or not question.strip():
        return "Please enter a question.", None, None

    try:
        agent = Agent(dataframe, llm=get_llm_client())
        result = agent.process_request(question.strip())
    except (ValueError, RuntimeError) as e:
        logger.error("Request processing failed: %s", e)
        return str(e), None, None
    except Exception:
        logger.exception("Request processing failed.")
        return "An unexpected error occurred.", None, None

    return result["message"], result["table"], result["chart"]

def create_interface() -> gr.Blocks:

    with gr.Blocks(title="AI Data Analyst") as demo:

        gr.Markdown(
            """
            # AI Data Analyst

            Upload a CSV file with any columns and ask questions in natural language:
            totals, averages, counts, rankings and trends, with a chart.
            """
        )

        dataframe_state = gr.State()

        file_input = gr.File(label="Upload CSV", file_types=[".csv"], type="filepath")

        upload_status = gr.Markdown()

        question = gr.Textbox(label="Question", placeholder="Example: Total revenue by region")

        # The examples refer to the columns of data/sales.csv.
        gr.Examples(
            examples=[
                ["Show the top 5 products by revenue"],
                ["What is the average revenue?"],
                ["Plot monthly revenue in the North region"],
                ["Share of revenue by region as a pie chart"],
                ["How many sales were there per product?"]
            ],
            inputs=question
        )

        analyze_button = gr.Button("Analyze", variant="primary")

        message = gr.Textbox(label="Answer", interactive=False)

        table = gr.Dataframe(label="Table", interactive=False)

        chart = gr.Plot(label="Chart")

        # A new or removed file clears the previous answer, which referred to
        # the old data.
        clear_results = {"fn": lambda: ("", None, None), "outputs": [message, table, chart]}

        file_input.upload(
            fn=upload_csv,
            inputs=file_input,
            outputs=[dataframe_state, upload_status]
        ).then(**clear_results)

        file_input.clear(
            fn=lambda: (None, ""),
            outputs=[dataframe_state, upload_status]
        ).then(**clear_results)

        # The button and the Enter key run the same analysis.
        gr.on(
            triggers=[analyze_button.click, question.submit],
            fn=analyze_request,
            inputs=[dataframe_state, question],
            outputs=[message, table, chart]
        )

    return demo
