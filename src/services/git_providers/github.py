from __future__ import annotations
from typing import Optional
from tenacity import retry, stop_after_attempt, wait_exponential
from github import Github, GithubException

from .base import GitProvider
from ...models.task import Task

CLOSED_STATUSES = {"closed", "resolved", "done", "concluído", "fechado"}

class GitHubProvider(GitProvider):
    """
    Implementação para GitHub Issues usando PyGithub.
    """
    def __init__(self, token: str, repo_full_name: str, logger, dry_run: bool=False):
        super().__init__(logger)
        try:
            self.dry_run = dry_run
            self.gh = Github(token)
            self.repo = self.gh.get_repo(repo_full_name)
        except Exception as e:
            raise RuntimeError(f"[GitHub] Falha ao iniciar cliente: {e}") from e

    def _issue_body(self, task: Task) -> str:
        assignee = task.assignee or "Não atribuído"
        start = task.start_date or "-"
        due = task.due_date or "-"
        body = (
            f"**Origem:** Redmine"
            f"**Redmine ID:** {task.id}"
            f"**Projeto:** {task.project}"
            f"**Responsável:** {assignee}"
            f"**Início:** {start} | **Fim:** {due}"
            f"**Tempo gasto:** {task.spent_hours}h"
            f"---"
            f"{task.description or '_Sem descrição_'}"
        )
        return body

    def _labels(self, task: Task) -> list[str]:
        return [f"source:redmine", f"redmine-id:{task.id}"]

    def _find_issue_by_mapping(self, mapping: Optional[dict]):
        if not mapping:
            return None
        number = mapping.get("github_issue_number")
        if not number:
            return None
        try:
            return self.repo.get_issue(number)
        except Exception as e:
            self.logger.warning(f"[GitHub] Issue #{number} não encontrada: {e}")
            return None

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=8))
    def upsert_issue(self, task: Task, mapping: dict | None) -> dict:
        try:
            if self.dry_run:
                self.logger.info(f"[DRY-RUN][GitHub] upsert para Redmine #{task.id} - '{task.title}'")
                return mapping or {}

            existing = self._find_issue_by_mapping(mapping)

            if existing:
                existing.edit(
                    title=task.title or f"Redmine {task.id}",
                    body=self._issue_body(task),
                    labels=self._labels(task)
                )
                self.logger.info(f"[GitHub] Atualizada issue #{existing.number} para Redmine #{task.id}.")
                return {"github_issue_number": existing.number}
            else:
                new_issue = self.repo.create_issue(
                    title=task.title or f"Redmine {task.id}",
                    body=self._issue_body(task),
                    labels=self._labels(task)
                )
                self.logger.info(f"[GitHub] Criada issue #{new_issue.number} para Redmine #{task.id}.")
                return {"github_issue_number": new_issue.number}
        except GithubException as e:
            raise RuntimeError(f"[GitHub] Erro de API ao upsert issue: {e.data if hasattr(e, 'data') else e}") from e
        except Exception as e:
            raise RuntimeError(f"[GitHub] Falha ao upsert issue: {e}") from e

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=8))
    def close_issue_if_needed(self, task: Task, mapping: dict | None) -> dict | None:
        try:
            if self.dry_run:
                self.logger.info(f"[DRY-RUN][GitHub] close-check para Redmine #{task.id} - status '{task.status}'")
                return mapping

            if not mapping:
                return None

            gh_issue = self._find_issue_by_mapping(mapping)
            if not gh_issue:
                return mapping

            if (task.status or "").strip().lower() in CLOSED_STATUSES:
                if gh_issue.state.lower() != "closed":
                    gh_issue.edit(state="closed")
                    self.logger.info(f"[GitHub] Issue #{gh_issue.number} fechada (Redmine #{task.id}).")
            else:
                if gh_issue.state.lower() == "closed":
                    gh_issue.edit(state="open")
                    self.logger.info(f"[GitHub] Issue #{gh_issue.number} reaberta (Redmine #{task.id}).")

            return mapping
        except GithubException as e:
            raise RuntimeError(f"[GitHub] Erro de API ao fechar/reabrir issue: {e.data if hasattr(e, 'data') else e}") from e
        except Exception as e:
            raise RuntimeError(f"[GitHub] Falha ao fechar/reabrir issue: {e}") from e
