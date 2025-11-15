# Recette - LLM-backed recipe manager

Small example CLI that queries an LLM (OpenAI-compatible) to generate recipes
from user-provided ingredients and stores them locally in `recipes.json`.

Prerequisites
- Python 3.8+
- An OpenAI API key set in environment variable `OPENAI_API_KEY`.
- Install dependencies:

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1; python -m pip install -r requirements.txt
```

Quick examples

- Generate recipes interactively:

```powershell
python recette.py generate
```

- Generate and save recipes directly:

```powershell
python recette.py generate -i "chicken, garlic, lemon" -n 2 --save
```

- List saved recipes:

```powershell
python recette.py list
```

- Show a saved recipe:

```powershell
python recette.py show "Recipe Title"
```

Notes
- The script uses the `openai` Python package and expects a response in JSON from the model. If the model returns non-JSON text the script attempts to extract the JSON array.
- This is a minimal example intended as a starting point — ask before adding persistent DBs, tests, or CI.