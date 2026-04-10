"""agents/feedback_agent.py - closed learning loop."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import List, Optional
import httpx
from data.feedback_store import get_all, get_low_rated, rating_summary
from data.models import Feedback
from utils.config import get_settings
from utils.logger import get_logger, log_agent_step

log = get_logger(__name__)
_FILE = Path(".crowdwisdom_guidelines.txt")
_HERMES_DIR = Path.home() / ".hermes" / "skills"
_HERMES_FILE = _HERMES_DIR / "crowdwisdom_prompt_guidelines.py"
_SYS = (
    "You are an AI quality analyst. Analyse bad chat exchanges "
    "and produce IMPROVED INSTRUCTIONS (max 200 words, plain text) "
    "to prevent those mistakes."
)


class FeedbackAgent:
    NAME = "FeedbackAgent"

    def __init__(self):
        self._cfg = get_settings()

    def _analyse(self, examples: str) -> Optional[str]:
        cfg = self._cfg
        try:
            hdrs = {
                "Authorization": f"Bearer {cfg.openrouter_api_key}",
                "HTTP-Referer": "https://crowdwisdom.app",
                "Content-Type": "application/json",
            }
            payload = {
                "model": cfg.llm_model,
                "messages": [
                    {"role": "system", "content": _SYS},
                    {"role": "user", "content": "Bad exchanges:\n" + examples + "\n\nImproved instructions:"},
                ],
                "temperature": 0.3,
                "max_tokens": 512,
            }
            with httpx.Client(timeout=60) as c:
                r = c.post(
                    f"{cfg.openrouter_base_url}/chat/completions",
                    headers=hdrs,
                    json=payload,
                )
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
        except Exception as e:
            log.error("FeedbackAgent LLM: %s", e)
            return None

    def load_guidelines(self) -> str:
        if _HERMES_FILE.exists():
            try:
                ns = {}
                exec(_HERMES_FILE.read_text(), ns)  # noqa: S102
                return ns.get("CROWDWISDOM_GUIDELINES", "")
            except Exception:
                pass
        return _FILE.read_text() if _FILE.exists() else ""

    def run(self, min_bad_examples: int = 3) -> Optional[str]:
        log_agent_step(log, self.NAME, "START")
        bad = get_low_rated(20)
        if len(bad) < min_bad_examples:
            log.info("Not enough negative feedback (%d)", len(bad))
            return None
        examples = "\n\n".join(
            "Q:" + f.question[:200] + "\nA:" + f.answer[:300] +
            "\nComment:" + (f.comment or "none")
            for f in bad
        )
        instructions = self._analyse(examples)
        if not instructions:
            return None
        _HERMES_DIR.mkdir(parents=True, exist_ok=True)
        skill_lines = [
            "# Auto-generated " + datetime.utcnow().isoformat(),
            "CROWDWISDOM_GUIDELINES = '''",
            instructions.strip(),
            "'''",
            "",
        ]
        _HERMES_FILE.write_text("\n".join(skill_lines))
        _FILE.write_text(instructions)
        log_agent_step(log, self.NAME, "DONE", f"{len(instructions)} chars")
        return instructions

    def stats(self):
        return {
            "rating_summary": rating_summary(),
            "total_feedback": len(get_all(1000)),
            "guidelines_exist": _FILE.exists(),
        }
