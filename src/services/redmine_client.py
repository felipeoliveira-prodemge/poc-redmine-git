from __future__ import annotations
from typing import List, Optional
from datetime import datetime, timedelta
from tenacity import retry, stop_after_attempt, wait_exponential
from redminelib import Redmine
from redminelib.exceptions import AuthError, ResourceNotFoundError, ValidationError
from ..models.task import Task

class RedmineClient:
    """
    Client do Redmine usando python-redmine.
    """
    def __init__(self, url: str, api_key: str, logger, project_id: Optional[str|int]=None, updated_since_days: Optional[int]=None, category_ids: Optional[list[int]] = None, category_names: Optional[list[str]] = None):
        self.logger = logger
        try:
            self.redmine = Redmine(url, key=api_key)
            self.project_id = project_id
            self.updated_since_days = updated_since_days
            self.category_ids = category_ids
            #self.category_names = category_names
        except Exception as e:
            raise RuntimeError(f"[Redmine] Falha ao iniciar cliente: {e}") from e

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=8))
    def fetch_tasks(self) -> List[Task]:
        """
        Busca Issues do Redmine e retorna como Tasks.
        - Se 'updated_since_days' foi configurado, filtra por issues atualizadas nos últimos X dias.
        - Se 'spent_hours' não existir na issue, tenta buscar via time_entries.
        """
        try:
            filters = {}
            if self.project_id:
                filters["project_id"] = self.project_id
            if self.updated_since_days:
                updated_on = (datetime.utcnow() - timedelta(days=self.updated_since_days)).strftime("%Y-%m-%d")
                filters["updated_on"] = f">={updated_on}"
            if self.category_ids:
                filters["category_id"] = self.category_ids

            issues = self.redmine.issue.filter(**filters)
            tasks: List[Task] = []

            for issue in issues:
                task = Task.from_redmine_issue(issue)
                if task.spent_hours <= 0.0:
                    try:
                        entries = self.redmine.time_entry.filter(issue_id=issue.id)
                        total = sum(float(getattr(e, "hours", 0.0) or 0.0) for e in entries)
                        task.spent_hours = total
                    except Exception as inner:
                        self.logger.warning(f"[Redmine] Não foi possível recuperar time_entries para issue {issue.id}: {inner}")

                tasks.append(task)

            self.logger.info(f"[Redmine] {len(tasks)} tarefas obtidas.")
            return tasks
        except AuthError as e:
            raise RuntimeError("Credenciais do Redmine inválidas. Verifique REDMINE_API_KEY.") from e
        except (ResourceNotFoundError, ValidationError) as e:
            raise RuntimeError(f"Parâmetros de busca inválidos no Redmine: {e}") from e
        except Exception as e:
            raise RuntimeError(f"[Redmine] Erro ao buscar issues: {e}") from e
