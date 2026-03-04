import json
import os
from typing import Dict, Optional

class StateStore:
    """
    Armazena mapeamentos Redmine Issue ID -> Identificador no provedor Git.
    Ex.: {"12345": {"github_issue_number": 67}}
    """
    def __init__(self, state_file: str):
        self.state_file = state_file
        os.makedirs(os.path.dirname(state_file), exist_ok=True)
        self._data: Dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        try:
            if os.path.exists(self.state_file):
                with open(self.state_file, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            else:
                self._data = {}
        except Exception as e:
            raise RuntimeError(f"[State] Erro ao ler state_file: {e}") from e

    def save(self) -> None:
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            raise RuntimeError(f"[State] Erro ao salvar state_file: {e}") from e

    def get(self, redmine_id: int) -> Optional[dict]:
        try:
            return self._data.get(str(redmine_id))
        except Exception as e:
            raise RuntimeError(f"[State] Erro ao obter mapeamento: {e}") from e

    def set(self, redmine_id: int, mapping: dict) -> None:
        try:
            self._data[str(redmine_id)] = mapping
        except Exception as e:
            raise RuntimeError(f"[State] Erro ao definir mapeamento: {e}") from e
