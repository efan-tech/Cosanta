import json
from pathlib import Path

MEMORY_FILE = Path(__file__).parent / "data" / "jarvis_memory.json"

MAX_MESSAGES = 30


def load_history(system_prompt):
    if MEMORY_FILE.exists():
        try:
            history = json.loads(
                MEMORY_FILE.read_text(encoding="utf-8")
            )

            if isinstance(history, list):
                messages = [
                    item for item in history
                    if isinstance(item, dict)
                    and item.get("role") in ("user", "assistant")
                    and isinstance(item.get("content"), str)
                ]

                return [
                    {"role": "system", "content": system_prompt},
                    *messages[-MAX_MESSAGES:]
                ]

        except (json.JSONDecodeError, OSError):
            print("Previous memory could not be loaded.")

    return [{"role": "system", "content": system_prompt}]


def save_history(history):
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)

    messages = [
        item for item in history
        if item.get("role") in ("user", "assistant")
    ]

    messages = messages[-MAX_MESSAGES:]

    MEMORY_FILE.write_text(
        json.dumps(messages, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
