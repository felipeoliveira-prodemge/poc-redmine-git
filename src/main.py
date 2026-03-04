import sys
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import load_config
from .logger import get_logger
from .repositories.exporter import export_tasks
from .services.redmine_client import RedmineClient

def build_git_provider(git_cfg, logger, dry_run: bool):
    """
    Factory para instanciar o provider correto (Strategy).
    Imports são locais para evitar dependências desnecessárias no modo EXPORT_ONLY.
    """
    try:
        if git_cfg.provider == "github":
            from .services.git_providers.github import GitHubProvider
            if not git_cfg.github_token or not git_cfg.github_repo:
                raise ValueError("GITHUB_TOKEN e GITHUB_REPO são obrigatórios para provider=github.")
            return GitHubProvider(git_cfg.github_token, git_cfg.github_repo, logger, dry_run)

        elif git_cfg.provider == "gitlab":
            from .services.git_providers.gitlab import GitLabProvider
            if not git_cfg.gitlab_token or not git_cfg.gitlab_project_id:
                raise ValueError("GITLAB_TOKEN e GITLAB_PROJECT_ID são obrigatórios para provider=gitlab.")
            return GitLabProvider(
                token=git_cfg.gitlab_token,
                project_id=git_cfg.gitlab_project_id,
                logger=logger,
                dry_run=dry_run,
                base_url=(git_cfg.gitlab_url or "https://gitlab.com")
            )

        elif git_cfg.provider == "azure_devops":
            from .services.git_providers.azure_devops import AzureDevOpsProvider
            if not git_cfg.azdo_org_url or not git_cfg.azdo_project or not git_cfg.azdo_pat:
                raise ValueError("AZDO_ORG_URL, AZDO_PROJECT e AZDO_PAT são obrigatórios para provider=azure_devops.")
            return AzureDevOpsProvider(git_cfg.azdo_org_url, git_cfg.azdo_project, git_cfg.azdo_pat, logger, dry_run)

        else:
            raise ValueError(f"Provider desconhecido: {git_cfg.provider}")
    except Exception as e:
        raise RuntimeError(f"[Provider] Erro ao instanciar provider: {e}") from e

def run_once():
    """
    Executa uma rodada:
    - Busca Redmine
    - Exporta CSV/JSON
    - Se EXPORT_ONLY=false, sincroniza com provider Git.
    """
    redmine_cfg, git_cfg, app_cfg = load_config()
    logger = get_logger("redmine-sync-git", app_cfg.log_dir)

    try:
        logger.info("==== Início da execução ====")

        # 1) Redmine: buscar tarefas
        client = RedmineClient(
            redmine_cfg.url,
            redmine_cfg.api_key,
            logger=logger,
            project_id=redmine_cfg.project_id,
            updated_since_days=redmine_cfg.updated_since_days,            
            category_ids=redmine_cfg.category_ids,
            category_names=redmine_cfg.category_names

        )
        tasks = client.fetch_tasks()

        # 2) Exportar JSON/CSV
        json_path, csv_path = export_tasks(app_cfg.export_dir, tasks)
        logger.info(f"Exportações concluídas: JSON={json_path}, CSV={csv_path}")

        # 3) Se for somente exportação, encerrar com sucesso
        if app_cfg.export_only:
            logger.info("EXPORT_ONLY=true → sincronização com Git pulada. Encerrando.")
            logger.info("==== Execução concluída com sucesso (somente exportação) ====")
            return

        # 4) Caso contrário, seguir para sincronização com provider (quando habilitar)
        provider = build_git_provider(git_cfg, logger, app_cfg.dry_run)

        from .repositories.state_store import StateStore
        state = StateStore(app_cfg.state_file)

        for t in tasks:
            try:
                mapping = state.get(t.id)
                mapping = provider.upsert_issue(t, mapping)
                mapping = provider.close_issue_if_needed(t, mapping)
                if mapping:
                    state.set(t.id, mapping)
            except Exception as e:
                logger.error(f"[Sync] Falha na sincronização da tarefa Redmine #{t.id}: {e}")

        state.save()
        logger.info("==== Execução concluída com sucesso ====")
    except Exception as e:
        logger.error(f"[Run] Erro geral: {e}")
        sys.exit(1)

def run_scheduler():
    """
    Inicia agendador (APScheduler) com cron da variável SCHEDULE_CRON.
    """
    _, _, app_cfg = load_config()
    logger = get_logger("redmine-sync-git", app_cfg.log_dir)

    if not app_cfg.schedule_cron:
        logger.info("SCHEDULE_CRON vazio. Execução única.")
        run_once()
        return

    try:
        scheduler = BlockingScheduler(timezone=app_cfg.timezone)
        expr = app_cfg.schedule_cron.split()
        if len(expr) != 5:
            raise ValueError("SCHEDULE_CRON deve ter 5 campos (min hora dia_mes mes dia_semana). Ex.: '0 2 * * *'")

        trigger = CronTrigger(
            minute=expr[0],
            hour=expr[1],
            day=expr[2],
            month=expr[3],
            day_of_week=expr[4],
            timezone=app_cfg.timezone
        )
        scheduler.add_job(run_once, trigger, name="redmine_sync_job")
        logger.info(f"Agendador iniciado com CRON='{app_cfg.schedule_cron}' timezone='{app_cfg.timezone}'.")
        scheduler.start()
    except Exception as e:
        logger.error(f"[Scheduler] Erro ao iniciar agendador: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_scheduler()
