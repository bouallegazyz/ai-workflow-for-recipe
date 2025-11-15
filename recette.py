"""recette.py

Small CLI utility that queries an LLM (OpenAI-compatible) to generate recipes
based on ingredients provided by the user, and stores recipes locally in
`recipes.json`.

Usage examples are in the repository README.
"""
from __future__ import annotations

import argparse
import json
import os
import textwrap
from typing import List, Dict, Any, Optional

try:
    import openai
except Exception:
    openai = None

STORAGE_FILE = os.path.join(os.path.dirname(__file__), "recipes.json")


def generate_local_fallback(ingredients: str, n: int = 1) -> List[Dict[str, Any]]:
    """Very small local fallback to create simple recipe suggestions when the
    LLM is unavailable (quota, network, etc.). This is intentionally simple
    and deterministic so it can be used offline or for tests.
    """
    ings = [i.strip() for i in ingredients.split(",") if i.strip()]
    base = " and ".join(ings[:2]) if ings else "water"
    recipes: List[Dict[str, Any]] = []
    for i in range(1, n + 1):
        title = f"Simple {base} dish {i}"
        recipe = {
            "title": title,
            "ingredients": ings or ["water"],
            "steps": [
                f"Combine {', '.join(ings) if ings else 'water'} in a bowl.",
                "Mix until combined.",
                "Cook or serve as appropriate.",
            ],
            "servings": 1,
            "notes": "Automatically generated offline fallback."
        }
        recipes.append(recipe)
    return recipes


def load_recipes() -> Dict[str, Any]:
    if os.path.exists(STORAGE_FILE):
        with open(STORAGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_recipes(data: Dict[str, Any]) -> None:
    with open(STORAGE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def query_llm_for_recipes(ingredients: str, n: int = 3, model: str = "gpt-3.5-turbo") -> List[Dict[str, Any]]:
    """Query an LLM to produce recipes in JSON format.

    - Requires `OPENAI_API_KEY` in environment.
    - Uses OpenAI `openai` package if available, otherwise raises informative error.
    """
    if openai is None:
        raise RuntimeError("The 'openai' package is required. Install from requirements.txt")

    # Try several common environment variable names
    env_candidates = [
        "OPENAI_API_KEY",
        "OPENAI_KEY",
        "OPENAI_API_TOKEN",
        "OPENAI_API",
        "API_KEY",
    ]
    api_key = None
    for name in env_candidates:
        v = os.environ.get(name)
        if v:
            api_key = v
            break

    # If not found in env, try a simple .env file next to this script
    if not api_key:
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        if os.path.exists(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip('"').strip("'")
                        if k in env_candidates and v:
                            api_key = v
                            os.environ[k] = v
                            break
            except Exception:
                pass

    if not api_key:
        raise RuntimeError(
            "Set the environment variable OPENAI_API_KEY (or OPENAI_KEY / OPENAI_API_TOKEN / API_KEY), "
            "or place a key in a .env file next to the script using one of those names."
        )

    openai.api_key = api_key

    prompt = textwrap.dedent(
        f"""
        You are a helpful chef assistant.
        Given these available ingredients: {ingredients}
        Produce {n} recipe(s). Return valid JSON containing an array of objects with keys:
        - title (string)
        - ingredients (array of strings)
        - steps (array of strings)
        - servings (optional, number or string)
        - notes (optional)

        Return only JSON. Do not include any additional text.
        """
    )

    # Use chat completion style request
    resp = openai.ChatCompletion.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=800,
        temperature=0.8,
    )

    text = resp["choices"][0]["message"]["content"].strip()

    # Try to parse JSON directly. If that fails, attempt to extract JSON substring.
    try:
        data = json.loads(text)
    except Exception:
        # Find first { or [ and last matching bracket
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            snippet = text[start : end + 1]
            data = json.loads(snippet)
        else:
            raise ValueError("Could not parse JSON from model response:\n" + text)

    if not isinstance(data, list):
        raise ValueError("Expected a JSON array of recipes")

    return data


def add_recipes_to_storage(recipes: List[Dict[str, Any]]) -> None:
    storage = load_recipes()
    for r in recipes:
        title = r.get("title") or r.get("name")
        if not title:
            continue
        storage[title] = r
    save_recipes(storage)


def list_recipes() -> None:
    storage = load_recipes()
    if not storage:
        print("No saved recipes.")
        return
    for title in sorted(storage.keys()):
        print(f"- {title}")


def show_recipe(name: str) -> None:
    storage = load_recipes()
    r = storage.get(name)
    if not r:
        print(f"Recipe '{name}' not found.")
        return
    print(f"Title: {r.get('title')}")
    print("Ingredients:")
    for ing in r.get("ingredients", []):
        print(f"  - {ing}")
    print("Steps:")
    for i, step in enumerate(r.get("steps", []), start=1):
        print(f"  {i}. {step}")
    if r.get("notes"):
        print("Notes:")
        print(r["notes"])


def delete_recipe(name: str) -> None:
    storage = load_recipes()
    if name in storage:
        del storage[name]
        save_recipes(storage)
        print(f"Deleted '{name}'.")
    else:
        print(f"Recipe '{name}' not found.")


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="LLM-backed recipe manager")
    sub = parser.add_subparsers(dest="cmd")

    gen = sub.add_parser("generate", help="Generate recipes from ingredients")
    gen.add_argument("-i", "--ingredients", help="Comma-separated ingredients or free text")
    gen.add_argument("-n", type=int, default=3, help="Number of recipes to generate")
    gen.add_argument("--save", action="store_true", help="Save generated recipes to storage")
    gen.add_argument("--offline", action="store_true", help="Force using local offline generator instead of calling the LLM API")

    sub.add_parser("list", help="List saved recipes")

    show = sub.add_parser("show", help="Show saved recipe by title")
    show.add_argument("name", help="Recipe title")

    delete = sub.add_parser("delete", help="Delete saved recipe by title")
    delete.add_argument("name", help="Recipe title")

    args = parser.parse_args(argv)

    if args.cmd == "generate":
        gen = args
        ingredients = gen.ingredients
        if not ingredients:
            ingredients = input("Enter available ingredients (comma-separated or free text): \n")

        use_offline = getattr(gen, "offline", False)

        recipes = None
        if not use_offline:
            try:
                recipes = query_llm_for_recipes(ingredients, n=gen.n)
            except Exception as e:
                err_text = str(e)
                # Detect common quota / billing errors heuristically
                if "quota" in err_text.lower() or "exceed" in err_text.lower() or "billing" in err_text.lower():
                    print("Model error looks like a quota/billing issue:", err_text)
                    print("Check your OpenAI plan and billing dashboard: https://platform.openai.com/account/usage")
                    # Offer offline fallback
                    try:
                        ans = input("Use offline fallback generator instead? [y/N]: ")
                    except Exception:
                        ans = "N"
                    if ans.strip().lower() == "y":
                        recipes = generate_local_fallback(ingredients, n=gen.n)
                    else:
                        print("Aborting. Set up billing or use --offline to generate locally.")
                        return
                else:
                    print("Error while querying model:", err_text)
                    print("You can try again later or run with --offline to generate locally.")
                    return

        if recipes is None:
            # If still None (e.g., user chose offline earlier), ensure offline generation
            recipes = generate_local_fallback(ingredients, n=gen.n)

        for r in recipes:
            print("\n===", r.get("title", "Untitled"), "===")
            print("Ingredients:")
            for ing in r.get("ingredients", []):
                print(f"  - {ing}")
            print("Steps:")
            for i, s in enumerate(r.get("steps", []), 1):
                print(f"  {i}. {s}")

        if gen.save:
            add_recipes_to_storage(recipes)
            print(f"Saved {len(recipes)} recipe(s) to {STORAGE_FILE}")

    elif args.cmd == "list":
        list_recipes()

    elif args.cmd == "show":
        show_recipe(args.name)

    elif args.cmd == "delete":
        delete_recipe(args.name)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
