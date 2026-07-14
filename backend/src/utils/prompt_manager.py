"""Prompt template manager — loads and manages LLM prompt templates."""

from pathlib import Path
from typing import Optional

PROMPTS_DIR = Path(__file__).parent.parent.parent / "prompts"


class PromptManager:
    """Load and cache prompt templates from the prompts/ directory."""

    def __init__(self, prompts_dir: Optional[Path] = None):
        self._prompts_dir = prompts_dir or PROMPTS_DIR
        self._cache: dict[str, str] = {}

    def load(self, name: str) -> str:
        """Load a prompt template by name (e.g. 'content/game_review')."""
        if name in self._cache:
            return self._cache[name]

        file_path = self._prompts_dir / f"{name}.md"
        if not file_path.exists():
            raise FileNotFoundError(f"Prompt template not found: {file_path}")

        content = file_path.read_text(encoding="utf-8")
        self._cache[name] = content
        return content

    def reload(self, name: str) -> str:
        """Force reload a prompt from disk."""
        self._cache.pop(name, None)
        return self.load(name)

    def list_templates(self) -> list[str]:
        """List all available prompt template names."""
        templates = []
        for f in self._prompts_dir.rglob("*.md"):
            rel_path = f.relative_to(self._prompts_dir)
            templates.append(str(rel_path.with_suffix("")))
        return sorted(templates)


# Singleton
_prompt_manager: Optional[PromptManager] = None


def get_prompt_manager() -> PromptManager:
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager
