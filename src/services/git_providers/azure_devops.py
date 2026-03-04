from .base import GitProvider
from ...models.task import Task

class AzureDevOpsProvider(GitProvider):
    def __init__(self, org_url: str, project: str, pat: str, logger, dry_run: bool=False):
        super().__init__(logger)
        self.dry_run = dry_run
        self.logger.warning("[Azure DevOps] Provider está em modo stub (não implementado).")

    def upsert_issue(self, task: Task, mapping: dict | None) -> dict:
        try:
            if self.dry_run:
                self.logger.info("[DRY-RUN][Azure DevOps] upsert")
                return mapping or {}
            raise NotImplementedError
        except Exception as e:
            raise RuntimeError(f"[Azure DevOps] upsert_issue falhou: {e}") from e

    def close_issue_if_needed(self, task: Task, mapping: dict | None) -> dict | None:
        try:
            if self.dry_run:
                self.logger.info("[DRY-RUN][Azure DevOps] close-check")
                return mapping
            raise NotImplementedError
        except Exception as e:
            raise RuntimeError(f"[Azure DevOps] close_issue_if_needed falhou: {e}") from e
