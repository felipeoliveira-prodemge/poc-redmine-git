from __future__ import annotations

from typing import Optional, List
from tenacity import retry, stop_after_attempt, wait_exponential

import gitlab
from gitlab.exceptions import (
    GitlabAuthenticationError, GitlabGetError, GitlabCreateError,
    GitlabUpdateError, GitlabListError, GitlabError
)

from .base import GitProvider
from ...models.task import Task

CLOSED_STATUSES = {"closed", "resolved", "done", "concluído", "fechado"}

class GitLabProvider(GitProvider):
    """
    Provider para GitLab Issues usando python-gitlab.
    - Autentica via token pessoal (PAT).
    - Cria/atualiza issues com labels para rastrear origem Redmine.
    - Fecha/reabre issues conforme status da Task.
    - Mantém mapeamento local (mapping.json) usando 'gitlab_issue_iid'.
    """
    def __init__(self, token: str, project_id: str, logger, dry_run: bool = False, base_url: Optional[str] = None):
        super().__init__(logger)
        try:
            self.dry_run = dry_run
            base_url = base_url or "https://gitlab.com"
            self.gl = gitlab.Gitlab(base_url, private_token=token)
            self.gl.auth()
            self.project = self.gl.projects.get(project_id)
            self.logger.info(f"[GitLab] Conectado a '{base_url}', projeto '{project_id}'.")
        except GitlabAuthenticationError as e:
            raise RuntimeError("[GitLab] Falha de autenticação. Verifique GITLAB_TOKEN.") from e
        except GitlabGetError as e:
            raise RuntimeError(f"[GitLab] Projeto '{project_id}' não encontrado ou sem permissão.") from e
        except Exception as e:
            raise RuntimeError(f"[GitLab] Falha ao iniciar cliente: {e}") from e

    def _issue_body(self, task: Task) -> str:
        try:
            assignee = task.assignee or "Não atribuído"
            start = task.start_date or "-"
            due = task.due_date or "-"
            body = (
                f"**Origem:** Redmine
"
                f"**Redmine ID:** {task.id}
"
                f"**Projeto:** {task.project}
"
                f"**Responsável:** {assignee}
"
                f"**Início:** {start} | **Fim:** {due}
"
                f"**Tempo gasto:** {task.spent_hours}h

"
                f"---

"
                f"{task.description or '_Sem descrição_'}"
            )
            return body
        except Exception as e:
            self.logger.warning(f"[GitLab] Não foi possível montar body para Redmine #{task.id}: {e}")
            return task.description or "_Sem descrição_"

    def _labels(self, task: Task) -> List[str]:
        try:
            return [f"source:redmine", f"redmine-id:{task.id}"]
        except Exception as e:
            self.logger.warning(f"[GitLab] Falha ao compor labels da issue para Redmine #{task.id}: {e}")
            return [f"source:redmine"]

    def _find_issue_by_mapping(self, mapping: Optional[dict]):
        try:
            if not mapping:
                return None
            iid = mapping.get("gitlab_issue_iid")
            if not iid:
                return None
            return self.project.issues.get(iid)
        except GitlabGetError as e:
            self.logger.warning(f"[GitLab] Issue IID {mapping.get('gitlab_issue_iid')} não encontrada: {e}")
            return None
        except Exception as e:
            self.logger.warning(f"[GitLab] Falha ao recuperar issue pelo mapping: {e}")
            return None

    def _find_issue_by_label(self, redmine_id: int):
        try:
            issues = self.project.issues.list(
                labels=[f"redmine-id:{redmine_id}"],
                order_by="updated_at",
                sort="desc",
                per_page=1
            )
            if issues:
                return issues[0]
            return None
        except GitlabListError as e:
            self.logger.warning(f"[GitLab] Não foi possível listar issues por label (redmine-id:{redmine_id}): {e}")
            return None
        except Exception as e:
            self.logger.warning(f"[GitLab] Erro ao buscar por label redmine-id:{redmine_id}: {e}")
            return None

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=8))
    def upsert_issue(self, task: Task, mapping: dict | None) -> dict:
        try:
            if self.dry_run:
                self.logger.info(f"[DRY-RUN][GitLab] upsert para Redmine #{task.id} - '{task.title}'")
                return mapping or {}

            issue = self._find_issue_by_mapping(mapping)
            if issue is None:
                issue = self._find_issue_by_label(task.id)

            if issue:
                issue.title = task.title or f"Redmine {task.id}"
                issue.description = self._issue_body(task)
                issue.labels = self._labels(task)
                issue.save()
                self.logger.info(f"[GitLab] Atualizada issue IID {issue.iid} para Redmine #{task.id}.")
                return {"gitlab_issue_iid": int(issue.iid)}
            else:
                payload = {
                    "title": task.title or f"Redmine {task.id}",
                    "description": self._issue_body(task),
                    "labels": self._labels(task),
                }
                new_issue = self.project.issues.create(payload)
                self.logger.info(f"[GitLab] Criada issue IID {new_issue.iid} para Redmine #{task.id}.")
                return {"gitlab_issue_iid": int(new_issue.iid)}

        except (GitlabCreateError, GitlabUpdateError, GitlabError) as e:
            raise RuntimeError(f"[GitLab] Erro de API ao upsert issue de Redmine #{task.id}: {e}") from e
        except Exception as e:
            raise RuntimeError(f"[GitLab] Falha inesperada ao upsert issue de Redmine #{task.id}: {e}") from e

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=8))
    def close_issue_if_needed(self, task: Task, mapping: dict | None) -> dict | None:
        try:
            if self.dry_run:
                self.logger.info(f"[DRY-RUN][GitLab] close-check para Redmine #{task.id} - status '{task.status}'")
                return mapping

            issue = self._find_issue_by_mapping(mapping)
            if issue is None:
                issue = self._find_issue_by_label(task.id)
                if issue is None:
                    return mapping

            status_norm = (task.status or "").strip().lower()
            is_closed_state = status_norm in CLOSED_STATUSES
            current = (issue.state or "").lower()

            if is_closed_state and current != "closed":
                issue.close()
                self.logger.info(f"[GitLab] Issue IID {issue.iid} fechada (Redmine #{task.id}).")
            elif not is_closed_state and current == "closed":
                issue.reopen()
                self.logger.info(f"[GitLab] Issue IID {issue.iid} reaberta (Redmine #{task.id}).")

            return mapping
        except (GitlabUpdateError, GitlabError) as e:
            raise RuntimeError(f"[GitLab] Erro de API ao fechar/reabrir issue (Redmine #{task.id}): {e}") from e
        except Exception as e:
            raise RuntimeError(f"[GitLab] Falha ao fechar/reabrir issue (Redmine #{task.id}): {e}") from e
