"""
Multi-Agent System: Meal Planner Agent + Robotics Agent with A2A Communication
==============================================================================
Session 5: The Challenge - Robotic Chef Platform

This module implements the Agent-to-Agent (A2A) pipeline:
1. Meal Planner Agent receives budget + servings + diet constraints
2. It calls the Recipe MCP Server to select the best meal
3. It creates a structured meal specification for the Robotics Agent
4. The Robotics Agent uses the Robotics MCP Server to design a robot
5. The final robot specification is returned

All LLM calls go through llm_client (local LLM service via requests).
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import llm_client

# Directory containing the MCP server scripts
SERVER_DIR = Path(__file__).parent


# ---------------------------------------------------------------------------
# Core: Run an agent loop with an MCP server
# ---------------------------------------------------------------------------

async def run_agent_with_mcp(
    server_script: str,
    system_prompt: str,
    user_message: str,
    status_callback=None,
) -> str:
    def _status(msg: str):
        if status_callback:
            status_callback(msg)

    def looks_like_fake_tool_output(text: str) -> bool:
        if not text:
            return False

        suspicious_patterns = [
            '{"name": "recommend_platform"',
            '"component_id": "COMP-0',
            '"sensor_name":',
            '"actuator_name":',
            "Based on the task description, these components",
            "Please refine the design using the provided tools.",
            "system\n```json",
            "\nuser",
        ]

        return any(p in text for p in suspicious_patterns)

    _status(f"Starting MCP server: {Path(server_script).name}")

    server_path = str(Path(server_script).resolve())
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_path],
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            _status("MCP session initialised")

            tools_result = await session.list_tools()
            tools = [
                {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": t.inputSchema
                    if t.inputSchema
                    else {"type": "object", "properties": {}},
                }
                for t in tools_result.tools
            ]

            _status(
                f"Discovered {len(tools)} tools: "
                f"{', '.join(t['name'] for t in tools)}"
            )

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ]

            last_content = ""
            tool_calls_made = 0

            for iteration in range(12):
                _status(f"LLM call (iteration {iteration + 1})")
                response = llm_client.chat(messages, tools=tools)

                if response["tool_calls"]:
                    tool_calls_made += len(response["tool_calls"])
                    messages.append(
                        {"role": "assistant", "content": response["raw"]}
                    )

                    for tc in response["tool_calls"]:
                        fn_name = tc["name"]
                        fn_args = tc["arguments"]

                        _status(f"Calling tool: {fn_name}")

                        try:
                            result = await session.call_tool(fn_name, fn_args)
                            tool_output = ""
                            if result.content:
                                for content_block in result.content:
                                    if hasattr(content_block, "text"):
                                        tool_output += content_block.text
                            _status(
                                f"Tool {fn_name} returned {len(tool_output)} chars"
                            )
                        except Exception as e:
                            tool_output = json.dumps({"error": str(e)})
                            _status(f"Tool {fn_name} error: {e}")

                        messages.append(
                            {
                                "role": "tool",
                                "name": fn_name,
                                "content": tool_output,
                            }
                        )
                else:
                    final_text = response.get("content", "") or ""

                    if looks_like_fake_tool_output(final_text):
                        _status("Detected malformed final response; requesting grounded answer")
                        messages.append(
                            {
                                "role": "assistant",
                                "content": final_text,
                            }
                        )
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    "Your previous response was not a valid final answer. "
                                    "Do not output raw tool calls, transcript fragments, or invented IDs. "
                                    "Use only real components returned by the tools in this session. "
                                    "Now provide the final grounded answer in the required section format."
                                ),
                            }
                        )
                        continue

                    if "robotics_mcp_server.py" in server_script and tool_calls_made == 0:
                        _status("No robotics tools were used; forcing tool-grounded answer")
                        messages.append(
                            {
                                "role": "assistant",
                                "content": final_text,
                            }
                        )
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    "You must use the robotics tools before giving a final answer. "
                                    "Start with recommend_platform(task_description), then refine with "
                                    "search_components, search_sensors, search_actuators, and "
                                    "get_component_details for final selections."
                                ),
                            }
                        )
                        continue

                    _status("Agent produced final response")
                    return final_text

                last_content = response.get("content", "") or ""

            _status("Max iterations reached")
            return (
                last_content
                or "Agent did not produce a final response within the iteration limit."
            )


# ---------------------------------------------------------------------------
# Agent 1: Meal Planner Agent
# ---------------------------------------------------------------------------

FOOD_ANALYSIS_SYSTEM_PROMPT = """\
You are Agent 1, the Meal Planner Agent.

Your job is to choose one dish that best fits the user's:
- total budget
- number of people
- dietary constraint
- nutrition priority

Use the available tools to:
1. list dishes if needed
2. find meals within budget
3. inspect nutrition and price of promising options
4. get full meal details for the best choice
5. get safety requirements if relevant

Important rules:
- Stay within the total budget.
- Respect vegetarian constraints strictly.
- Prioritise protein when high_protein=True.
- Prefer balanced meals when high_protein=False.
- Choose exactly ONE best dish.
- Do not waste tool calls on too many irrelevant options once a strong best fit is found.

Your final answer must use these exact sections:

## Meal Decision
- chosen dish
- cuisine
- difficulty
- servings

## Cost Breakdown
- price per serving
- total cost
- budget fit statement

## Nutrition Summary
- total protein
- total calories
- vitamins
- dietary suitability

## Why This Dish Was Chosen
- explain clearly why it is the best trade-off for the given request

## Cooking Method
- short method summary
- key robot skills required

## Robot Task Specification
Provide a short structured handoff for Agent 2 including:
- chosen dish
- servings
- total cost
- cooking method
- key robot skills required
- major safety considerations

Be specific, practical, and concise.
"""


async def run_food_analysis_agent(
    budget: float,
    servings: int,
    vegetarian: bool,
    high_protein: bool,
    status_callback=None,
) -> str:
    """
    Run Agent 1: Meal Planner Agent.

    Connects to the Recipe MCP Server and selects the best meal based on
    budget, servings, and dietary constraints.

    Args:
        budget: Total available budget in GBP
        servings: Number of people / servings required
        vegetarian: Whether the meal must be vegetarian
        high_protein: Whether to prioritise high-protein meals
        status_callback: Optional callable(str) for real-time status updates

    Returns:
        A structured meal specification string for Agent 2
    """
    server_script = str(SERVER_DIR / "recipe_mcp_server.py")
    user_message = (
        f"Choose the best meal for a total budget of £{budget:.2f}, "
        f"for {servings} people, vegetarian={vegetarian}, "
        f"high_protein={high_protein}. "
        f"Use the tools to compare suitable meals, then produce a structured meal "
        f"decision and a Robot Task Specification for Agent 2."
    )

    return await run_agent_with_mcp(
        server_script=server_script,
        system_prompt=FOOD_ANALYSIS_SYSTEM_PROMPT,
        user_message=user_message,
        status_callback=status_callback,
    )


# ---------------------------------------------------------------------------
# Agent 2: Robotics Designer Agent
# ---------------------------------------------------------------------------

ROBOTICS_DESIGN_SYSTEM_PROMPT = """\
You are Agent 2, the Robotics Design Agent.

You receive a meal specification from Agent 1 and must design a practical
robotic cooking platform for that selected dish.

You MUST use the available tools and select real components from the database.
Do not invent component IDs or component names.

Recommended approach:
1. First use recommend_platform(task_description) to get an initial shortlist.
2. Then use search_components(...) to find:
   - a robot arm
   - a base or pedestal
   - a controller
   - a frame
   - a power system
3. Use search_sensors(...) to find:
   - temperature sensors
   - vision sensors
   - force/proximity sensors if needed
4. Use search_actuators(...) to find:
   - grippers
   - stirrers
   - pumps / nozzles / cutters if relevant
5. Use get_component_details(id) to inspect final shortlisted items before choosing them.

Design rules:
- Prefer a stationary kitchen platform unless mobility is clearly needed.
- Prefer collaborative and food-safe components when the meal is prepared near humans.
- Match components directly to the cooking method and robot skills in the meal specification.
- Include temperature monitoring whenever boiling, frying, simmering, or hot dispensing is involved.
- Include force sensing if stirring, tool contact, or compliant food handling is important.
- Include a safety controller for hot-surface kitchen operation.
- Keep the system practical rather than futuristic.

Your final answer must use these exact sections:

## Robot Design Overview
- robot type
- why it suits the chosen dish
- single-arm vs dual-arm decision
- stationary vs mobile decision

## Selected Components
For each selected component, provide:
- component ID and name
- role in the system
- why it was selected

You should normally include:
- 1 robot arm
- 1 base or pedestal
- 1 controller
- 1 frame
- 1 power component
- 1 safety component if appropriate

## Sensor Suite
For each selected sensor, provide:
- sensor ID and name
- what it monitors
- where it should be mounted
- why it is needed

## Actuators and End-Effectors
For each selected actuator or end-effector, provide:
- actuator ID and name
- task performed
- why it is needed

## Motion and Control Requirements
- required robot movements
- speed or timing needs
- force or precision needs
- coordination needs across cooking steps

## Safety and Compliance
- heat safety
- food safety
- emergency stop or failure handling
- why the chosen safety components are appropriate

## Platform Summary
Provide:
- a short overall summary
- which cooking steps can be automated
- which may still need supervision
- estimated autonomy percentage

Important:
- Use real IDs from the database only.
- Never invent component names or IDs.
- Do not output raw tool calls or JSON transcripts.
- Do not finalise until you have used the tools.
- For every final selected component, sensor, or actuator, prefer inspecting it with get_component_details(id) first.
- If a needed item is not in the database, say so instead of guessing.
"""


async def run_robotics_agent(task_specification: str, status_callback=None) -> str:
    """
    Run Agent 2: Robotics Designer Agent.

    Connects to the Robotics MCP Server and designs a complete robotic platform
    based on the meal specification from Agent 1.

    Args:
        task_specification: Structured meal specification from Agent 1
        status_callback: Optional callable(str) for real-time status updates

    Returns:
        A detailed robot design specification string
    """
    server_script = str(SERVER_DIR / "robotics_mcp_server.py")
    user_message = (
        "Design a robotic cooking platform for the selected meal below. "
        "Use the task specification carefully, especially the cooking method, "
        "robot skills, servings, and safety considerations. "
        "Start by using recommend_platform(task_description), then refine the design "
        "using the component, sensor, and actuator search tools.\n\n"
        f"--- MEAL SPECIFICATION ---\n{task_specification}\n--- END SPECIFICATION ---"
    )

    return await run_agent_with_mcp(
        server_script=server_script,
        system_prompt=ROBOTICS_DESIGN_SYSTEM_PROMPT,
        user_message=user_message,
        status_callback=status_callback,
    )


# ---------------------------------------------------------------------------
# Pipeline: Full Robotic Chef Pipeline (A2A)
# ---------------------------------------------------------------------------

async def run_robotic_chef_pipeline(
    budget: float,
    servings: int,
    vegetarian: bool,
    high_protein: bool,
    status_callback=None,
) -> dict:
    """
    Run the full Robotic Chef A2A pipeline.

    This is the main entry point that orchestrates both agents:
    1. Runs the Meal Planner Agent to select the best meal
    2. Passes the meal specification to the Robotics Designer Agent
    3. Returns both outputs

    Args:
        budget: Total available budget in GBP
        servings: Number of servings required
        vegetarian: Whether the meal must be vegetarian
        high_protein: Whether to prioritise high-protein meals
        status_callback: Optional callable(str) for real-time status updates

    Returns:
        A dict with keys:
            - 'food_analysis': str - The Meal Planner Agent's output
            - 'robot_design': str - The Robotics Designer Agent's output
    """

    def _status(msg: str):
        if status_callback:
            status_callback(msg)

    _status("=== Stage 1: Meal Planner Agent ===")
    food_analysis = await run_food_analysis_agent(
        budget=budget,
        servings=servings,
        vegetarian=vegetarian,
        high_protein=high_protein,
        status_callback=status_callback,
    )
    _status("Meal Planner Agent complete")

    _status("=== Stage 2: Robotics Designer Agent ===")
    robot_design = await run_robotics_agent(
        task_specification=food_analysis,
        status_callback=status_callback,
    )
    _status("Robotics Designer Agent complete")

    return {
        "food_analysis": food_analysis,
        "robot_design": robot_design,
    }


# ---------------------------------------------------------------------------
# CLI entry point (for testing without Streamlit)
# ---------------------------------------------------------------------------

async def _main():
    """Run the pipeline from the command line for testing."""
    import argparse

    parser = argparse.ArgumentParser(description="Robotic Chef Pipeline - CLI")
    parser.add_argument("--budget", type=float, default=12.0)
    parser.add_argument("--servings", type=int, default=2)
    parser.add_argument("--vegetarian", action="store_true")
    parser.add_argument("--high-protein", action="store_true")
    args = parser.parse_args()

    def print_status(msg: str):
        print(f"  [{msg}]")

    print("\nRobotic Chef Pipeline")
    print("=" * 60)
    print(
        f"Budget: £{args.budget:.2f}, Servings: {args.servings}, "
        f"Vegetarian: {args.vegetarian}, High protein: {args.high_protein}"
    )

    result = await run_robotic_chef_pipeline(
        budget=args.budget,
        servings=args.servings,
        vegetarian=args.vegetarian,
        high_protein=args.high_protein,
        status_callback=print_status,
    )

    print("\n" + "=" * 60)
    print("MEAL PLANNER OUTPUT (Agent 1)")
    print("=" * 60)
    print(result["food_analysis"])

    print("\n" + "=" * 60)
    print("ROBOT DESIGN OUTPUT (Agent 2)")
    print("=" * 60)
    print(result["robot_design"])


if __name__ == "__main__":
    asyncio.run(_main())