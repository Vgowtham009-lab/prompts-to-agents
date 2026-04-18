"""
Robotic Chef Platform - Multi-Agent AI System
=============================================
Session 5: The Challenge - Agent-to-Agent (A2A) Integration

This Streamlit app integrates two AI agents:
- Agent 1: Meal Planner Agent
- Agent 2: Robotics Agent

Run with:
    streamlit run app.py
"""

import asyncio
import os

import streamlit as st
from dotenv import load_dotenv

from agents import run_robotic_chef_pipeline

load_dotenv()

st.set_page_config(
    page_title="Smart Budget RobotChef",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("How It Works")
    st.markdown(
        """
        This app demonstrates **Agent-to-Agent (A2A)** communication.

        **1. Meal Planner Agent**
        - Uses the Recipe MCP Server
        - Chooses a dish based on budget, servings, and nutrition
        - Produces a structured handoff for Agent 2

        **2. Robotics Design Agent**
        - Receives the handoff from Agent 1
        - Uses the Robotics MCP Server
        - Designs a cooking robot for the selected meal
        """
    )

    st.divider()
    st.header("Meal Constraints")
    budget = st.slider("Budget (£)", min_value=5, max_value=30, value=12)
    servings = st.selectbox("Number of people", [1, 2, 3, 4], index=1)
    vegetarian = st.checkbox("Vegetarian meal")
    high_protein = st.checkbox("High-protein priority")

    st.divider()
    st.header("Quick Test Prompts")
    st.markdown(
        """
        **Prompt 1**
        - £12 budget
        - 2 people
        - High-protein

        **Prompt 2**
        - £20 budget
        - 2 people
        - Vegetarian
        """
    )

    st.divider()
    st.caption(
        "AI Workshop - Session 5: The Challenge\n\n"
        "University of Hertfordshire"
    )

# ---------------------------------------------------------------------------
# Main content
# ---------------------------------------------------------------------------

st.title("🤖 Smart Budget RobotChef")
st.markdown("### Agent-to-Agent Multi-Agent System")
st.markdown(
    """
    This system:
    1. **Chooses a meal** using budget, servings, and nutrition needs
    2. **Passes the selected meal** to a Robotics Design Agent
    3. **Designs a cooking robot** matched to that meal

    This demonstrates a practical A2A workflow where Agent 1 makes the planning
    decision and Agent 2 turns that decision into a robot design.
    """
)

# ---------------------------------------------------------------------------
# LLM service check
# ---------------------------------------------------------------------------

llm_token = os.getenv("LLM_API_TOKEN", "")

if not llm_token or llm_token == "your-token-here":
    st.warning(
        "**LLM API token not configured.** "
        "Please create a `.env` file in the session5 directory with:\n\n"
        "```\nLLM_SERVICE_URL=http://localhost:8000\nLLM_API_TOKEN=your-token\n```\n"
    )

# ---------------------------------------------------------------------------
# Run button
# ---------------------------------------------------------------------------

run_button = st.button(
    "Plan Meal + Design Robot",
    type="primary",
    use_container_width=True,
)

# ---------------------------------------------------------------------------
# Pipeline execution
# ---------------------------------------------------------------------------

if run_button:
    status_container = st.status(
        "Running multi-agent pipeline...", expanded=True
    )
    status_lines = []

    def status_callback(msg: str):
        status_lines.append(msg)
        with status_container:
            st.text(msg)

    try:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor() as pool:
                result = pool.submit(
                    asyncio.run,
                    run_robotic_chef_pipeline(
                        budget=budget,
                        servings=servings,
                        vegetarian=vegetarian,
                        high_protein=high_protein,
                        status_callback=status_callback,
                    ),
                ).result()
        else:
            result = asyncio.run(
                run_robotic_chef_pipeline(
                    budget=budget,
                    servings=servings,
                    vegetarian=vegetarian,
                    high_protein=high_protein,
                    status_callback=status_callback,
                )
            )

        status_container.update(
            label="Pipeline complete!",
            state="complete",
            expanded=False,
        )

        st.divider()

        summary_col1, summary_col2, summary_col3, summary_col4 = st.columns(4)
        summary_col1.metric("Budget", f"£{budget}")
        summary_col2.metric("People", str(servings))
        summary_col3.metric("Vegetarian", "Yes" if vegetarian else "No")
        summary_col4.metric("High Protein", "Yes" if high_protein else "No")

        with st.expander("Agent 1: Meal Planner", expanded=True):
            st.markdown(result["food_analysis"])

        with st.expander("Agent 2: Robot Designer", expanded=True):
            st.markdown(result["robot_design"])

    except Exception as e:
        status_container.update(label="Pipeline failed", state="error")
        st.error(f"An error occurred: {e}")
        st.exception(e)