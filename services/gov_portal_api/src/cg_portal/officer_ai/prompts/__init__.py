from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent
LANGUAGE_NAMES = {"en": "English", "si": "Sinhala", "ta": "Tamil"}


@lru_cache
def load(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


def fill(template: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    return template


def render(node: str, values: dict[str, str]) -> str:
    """A node's instruction: the shared officer rules, then the node's own."""
    return fill(f"{load('shared_rules')}\n\n{load(node)}", values)
