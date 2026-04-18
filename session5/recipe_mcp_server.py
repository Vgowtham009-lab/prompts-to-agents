"""
Recipe MCP Server - Meal Planning Tools
=======================================
Session 5: The Challenge - Robotic Chef Platform

This MCP server provides tools for selecting meals based on budget,
servings, and nutrition needs. It also provides structured cooking
information that can be passed to the Robotics Design Agent.
"""

import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Recipe Agent")

# ---------------------------------------------------------------------------
# Inline Meal Database
# ---------------------------------------------------------------------------

DISHES = {
    "chicken carbonara": {
        "name": "Chicken Carbonara",
        "cuisine": "Italian",
        "diet_type": "non-veg",
        "difficulty": "beginner",
        "prep_time_minutes": 10,
        "cook_time_minutes": 20,
        "servings_base": 1,
        "price_per_serving_gbp": 5.20,
        "protein_g": 29,
        "calories_kcal": 620,
        "vitamins": ["B12", "D", "Calcium"],
        "tags": ["high-protein", "pasta"],
        "method": "boil pasta, pan-cook chicken, stir sauce",
        "robot_skills": ["boiling", "stirring", "temperature control", "dispensing"],
        "ingredients": [
            {"item": "pasta", "quantity": "100g"},
            {"item": "chicken breast", "quantity": "120g"},
            {"item": "cream sauce", "quantity": "80ml"},
            {"item": "cheese", "quantity": "25g"},
        ],
        "safety": [
            "Cook chicken thoroughly before serving.",
            "Avoid overheating the sauce.",
            "Handle boiling water carefully.",
        ],
    },
    "tuna pasta": {
        "name": "Tuna Pasta",
        "cuisine": "International",
        "diet_type": "non-veg",
        "difficulty": "beginner",
        "prep_time_minutes": 8,
        "cook_time_minutes": 15,
        "servings_base": 1,
        "price_per_serving_gbp": 4.80,
        "protein_g": 27,
        "calories_kcal": 590,
        "vitamins": ["B12", "D", "Omega-3"],
        "tags": ["high-protein", "budget"],
        "method": "boil pasta, mix tuna sauce, stir",
        "robot_skills": ["boiling", "mixing", "stirring", "dispensing"],
        "ingredients": [
            {"item": "pasta", "quantity": "100g"},
            {"item": "tuna", "quantity": "100g"},
            {"item": "tomato sauce", "quantity": "100ml"},
        ],
        "safety": [
            "Handle boiling water carefully.",
            "Ensure hot contents are stirred evenly.",
        ],
    },
    "tofu noodle bowl": {
        "name": "Tofu Noodle Bowl",
        "cuisine": "Asian",
        "diet_type": "vegetarian",
        "difficulty": "beginner",
        "prep_time_minutes": 10,
        "cook_time_minutes": 15,
        "servings_base": 1,
        "price_per_serving_gbp": 4.60,
        "protein_g": 22,
        "calories_kcal": 500,
        "vitamins": ["Calcium", "Iron"],
        "tags": ["high-protein", "balanced", "vegetarian"],
        "method": "boil noodles, pan-fry tofu, toss vegetables",
        "robot_skills": ["boiling", "pan-frying", "mixing", "timing"],
        "ingredients": [
            {"item": "noodles", "quantity": "100g"},
            {"item": "tofu", "quantity": "120g"},
            {"item": "mixed vegetables", "quantity": "150g"},
        ],
        "safety": [
            "Use correct heat control when frying tofu.",
            "Avoid oil splashes during pan-frying.",
        ],
    },
    "lentil curry with rice": {
        "name": "Lentil Curry with Rice",
        "cuisine": "Indian",
        "diet_type": "vegan",
        "difficulty": "beginner",
        "prep_time_minutes": 10,
        "cook_time_minutes": 25,
        "servings_base": 1,
        "price_per_serving_gbp": 3.40,
        "protein_g": 18,
        "calories_kcal": 560,
        "vitamins": ["Folate", "Iron", "Magnesium"],
        "tags": ["balanced", "budget", "vegetarian"],
        "method": "boil lentils, simmer curry, boil rice",
        "robot_skills": ["boiling", "simmering", "stirring", "portioning"],
        "ingredients": [
            {"item": "lentils", "quantity": "100g"},
            {"item": "rice", "quantity": "100g"},
            {"item": "curry sauce", "quantity": "150ml"},
        ],
        "safety": [
            "Monitor simmering temperature carefully.",
            "Handle hot liquids with care.",
        ],
    },
    "bean chili with rice": {
        "name": "Bean Chili with Rice",
        "cuisine": "Mexican-inspired",
        "diet_type": "vegan",
        "difficulty": "beginner",
        "prep_time_minutes": 10,
        "cook_time_minutes": 20,
        "servings_base": 1,
        "price_per_serving_gbp": 3.90,
        "protein_g": 17,
        "calories_kcal": 570,
        "vitamins": ["Iron", "Folate", "Vitamin C"],
        "tags": ["balanced", "vegetarian", "budget"],
        "method": "simmer beans, cook rice, portion",
        "robot_skills": ["simmering", "boiling", "portioning", "timing"],
        "ingredients": [
            {"item": "beans", "quantity": "120g"},
            {"item": "rice", "quantity": "100g"},
            {"item": "tomato chili sauce", "quantity": "120ml"},
        ],
        "safety": [
            "Handle hot sauce carefully.",
            "Ensure even heating during simmering.",
        ],
    },
    "egg fried rice": {
        "name": "Egg Fried Rice",
        "cuisine": "Asian",
        "diet_type": "vegetarian",
        "difficulty": "beginner",
        "prep_time_minutes": 8,
        "cook_time_minutes": 12,
        "servings_base": 1,
        "price_per_serving_gbp": 3.80,
        "protein_g": 16,
        "calories_kcal": 540,
        "vitamins": ["B12", "Iron"],
        "tags": ["balanced", "budget"],
        "method": "boil rice, fry vegetables, stir egg",
        "robot_skills": ["boiling", "frying", "stirring", "timing"],
        "ingredients": [
            {"item": "rice", "quantity": "100g"},
            {"item": "egg", "quantity": "2"},
            {"item": "mixed vegetables", "quantity": "120g"},
        ],
        "safety": [
            "Cook egg thoroughly.",
            "Avoid oil splashes while frying.",
        ],
    },
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def find_dish(dish_name: str):
    key = dish_name.lower().strip()
    dish = DISHES.get(key)

    if dish is None:
        for db_key, db_dish in DISHES.items():
            if key in db_key or db_key in key:
                return db_dish
    return dish


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def list_dishes() -> str:
    """List all available dishes in the meal database."""
    result = []
    for _, dish in DISHES.items():
        result.append(
            {
                "name": dish["name"],
                "diet_type": dish["diet_type"],
                "price_per_serving_gbp": dish["price_per_serving_gbp"],
                "protein_g": dish["protein_g"],
                "calories_kcal": dish["calories_kcal"],
                "tags": dish["tags"],
            }
        )
    return json.dumps(result, indent=2)


@mcp.tool()
def get_nutrition(dish_name: str) -> str:
    """
    Get nutritional information for a specific dish.

    Args:
        dish_name: Name of the dish
    """
    dish = find_dish(dish_name)
    if dish is None:
        return json.dumps(
            {
                "error": f"Dish '{dish_name}' not found.",
                "available_dishes": sorted(DISHES.keys()),
            },
            indent=2,
        )

    result = {
        "name": dish["name"],
        "protein_g": dish["protein_g"],
        "calories_kcal": dish["calories_kcal"],
        "vitamins": dish["vitamins"],
        "diet_type": dish["diet_type"],
        "tags": dish["tags"],
    }
    return json.dumps(result, indent=2)


@mcp.tool()
def get_price(dish_name: str, servings: int = 1) -> str:
    """
    Get the estimated total price for a dish for the requested servings.

    Args:
        dish_name: Name of the dish
        servings: Number of servings required
    """
    dish = find_dish(dish_name)
    if dish is None:
        return json.dumps(
            {
                "error": f"Dish '{dish_name}' not found.",
                "available_dishes": sorted(DISHES.keys()),
            },
            indent=2,
        )

    total_price = round(dish["price_per_serving_gbp"] * servings, 2)
    return json.dumps(
        {
            "name": dish["name"],
            "servings": servings,
            "price_per_serving_gbp": dish["price_per_serving_gbp"],
            "total_price_gbp": total_price,
        },
        indent=2,
    )


@mcp.tool()
def get_meal_details(dish_name: str, servings: int = 1) -> str:
    """
    Get full structured meal details for a chosen dish.

    Args:
        dish_name: Name of the dish
        servings: Number of servings required
    """
    dish = find_dish(dish_name)
    if dish is None:
        return json.dumps(
            {
                "error": f"Dish '{dish_name}' not found.",
                "available_dishes": sorted(DISHES.keys()),
            },
            indent=2,
        )

    total_price = round(dish["price_per_serving_gbp"] * servings, 2)

    result = {
        "name": dish["name"],
        "cuisine": dish["cuisine"],
        "diet_type": dish["diet_type"],
        "difficulty": dish["difficulty"],
        "servings": servings,
        "prep_time_minutes": dish["prep_time_minutes"],
        "cook_time_minutes": dish["cook_time_minutes"],
        "total_time_minutes": dish["prep_time_minutes"] + dish["cook_time_minutes"],
        "total_price_gbp": total_price,
        "protein_total_g": dish["protein_g"] * servings,
        "calories_total_kcal": dish["calories_kcal"] * servings,
        "vitamins": dish["vitamins"],
        "method": dish["method"],
        "robot_skills": dish["robot_skills"],
        "ingredients": dish["ingredients"],
        "safety": dish["safety"],
    }
    return json.dumps(result, indent=2)


@mcp.tool()
def find_meals_within_budget(
    budget: float,
    servings: int = 2,
    vegetarian: bool = False,
    high_protein: bool = False,
) -> str:
    """
    Find meals that fit within budget and match nutrition constraints.

    Args:
        budget: Total budget in GBP
        servings: Number of servings
        vegetarian: Whether meal must be vegetarian
        high_protein: Whether to prioritise high protein
    """
    results = []

    for _, dish in DISHES.items():
        if vegetarian and dish["diet_type"] not in ["vegetarian", "vegan"]:
            continue

        total_price = round(dish["price_per_serving_gbp"] * servings, 2)
        if total_price > budget:
            continue

        protein_total = dish["protein_g"] * servings
        calories_total = dish["calories_kcal"] * servings

        score = 0
        if high_protein:
            score += protein_total * 2
        else:
            score += protein_total

        if "balanced" in dish["tags"]:
            score += 8
        if "budget" in dish["tags"]:
            score += 5

        score -= total_price * 1.2

        results.append(
            {
                "dish_name": dish["name"],
                "diet_type": dish["diet_type"],
                "servings": servings,
                "total_price_gbp": total_price,
                "protein_total_g": protein_total,
                "calories_total_kcal": calories_total,
                "vitamins": dish["vitamins"],
                "method": dish["method"],
                "robot_skills": dish["robot_skills"],
                "score": round(score, 2),
            }
        )

    results.sort(key=lambda x: x["score"], reverse=True)

    return json.dumps(
        {
            "budget_gbp": budget,
            "servings": servings,
            "vegetarian": vegetarian,
            "high_protein": high_protein,
            "matching_meals": results[:5],
        },
        indent=2,
    )


@mcp.tool()
def get_safety_requirements(dish_name: str) -> str:
    """
    Get safety considerations for a specific meal.

    Args:
        dish_name: Name of the dish
    """
    dish = find_dish(dish_name)
    if dish is None:
        return json.dumps(
            {
                "error": f"Dish '{dish_name}' not found.",
                "available_dishes": sorted(DISHES.keys()),
            },
            indent=2,
        )

    return json.dumps(
        {
            "dish": dish["name"],
            "method": dish["method"],
            "robot_skills": dish["robot_skills"],
            "safety_warnings": dish["safety"],
            "general_kitchen_safety": [
                "Keep heating surfaces monitored.",
                "Handle boiling liquids carefully.",
                "Avoid cross-contamination.",
                "Use temperature control for safe cooking.",
            ],
        },
        indent=2,
    )


if __name__ == "__main__":
    mcp.run()