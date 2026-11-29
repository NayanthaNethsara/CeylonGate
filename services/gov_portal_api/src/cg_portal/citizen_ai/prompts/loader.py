from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent


@lru_cache
def _load_template(filename: str) -> str:
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def render_prompt(
    node_name: str,
    *,
    language: str,
    today: str,
    memory_block: str = "",
    summary_block: str = "",
) -> str:
    """Compose shared citizen rules with a managed node prompt and runtime context."""
    shared = _load_template("shared_rules.md")
    node = _load_template(f"{node_name}.md")
    composed = f"{shared.strip()}\n\n{node.strip()}"
    composed = composed.replace("{{language}}", language).replace("{{today}}", today)
    extras: list[str] = [f"language: {language}", f"today: {today}"]
    if memory_block.strip():
        extras.append(f"[Shared Citizen Memory]\n{memory_block.strip()}")
    if summary_block.strip():
        extras.append(f"[Session Summary]\n{summary_block.strip()}")
    return f"{composed}\n\n" + "\n\n".join(extras)
