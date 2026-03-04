import os,json, re
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class RedmineConfig:
    url: str
    api_key: str
    project_id: str | int | None
    updated_since_days: int | None 
    category_ids: list[int] | None
    category_names: list[str] | None
    # campos auxiliares apenas para parsing (opcional)
    category_keys: list[str] | None
    category_map_file: str | None


@dataclass
class GitConfig:
    provider: str  # "github" | "gitlab" | "azure_devops"
    github_token: str | None
    github_repo: str | None
    gitlab_token: str | None
    gitlab_project_id: str | None
    gitlab_url: str | None
    azdo_org_url: str | None
    azdo_project: str | None
    azdo_pat: str | None

@dataclass
class AppConfig:
    export_dir: str
    log_dir: str
    state_file: str
    dry_run: bool
    schedule_cron: str | None
    timezone: str
    export_only: bool

def _parse_ids_list(s: str | None) -> list[int] | None:
    s = (s or "").strip()
    if not s:
        return None
    parts = re.split(r"[,\s;|]+", s)
    return [int(p) for p in parts if p]

def _parse_names_list(s: str | None) -> list[str] | None:
    s = (s or "").strip()
    if not s:
        return None
    return [p.strip() for p in re.split(r"[,\s;|]+", s) if p.strip()]

def _parse_keys_list(s: str | None) -> list[str] | None:
    s = (s or "").strip()
    if not s:
        return None
    return [p.strip() for p in re.split(r"[,\s;|]+", s) if p.strip()]

def _load_category_map(path: str | None) -> dict[str, int]:
    if not path:
        return {}
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    # normaliza chaves como string; valores como int
    return {str(k): int(v) for k, v in raw.items()}


def load_config() -> tuple[RedmineConfig, GitConfig, AppConfig]:
    """
    Carrega configurações a partir de variáveis de ambiente (.env).
    """
    try:
        
        # 1) ler campos do .env
        category_ids_env  = _parse_ids_list(os.getenv("REDMINE_CATEGORY_IDS"))
        category_names    = _parse_names_list(os.getenv("REDMINE_CATEGORY_NAMES"))
        category_keys     = _parse_keys_list(os.getenv("REDMINE_CATEGORY_KEYS"))
        category_map_file = os.getenv("REDMINE_CATEGORY_MAP_FILE")

        # 2) resolver IDs a partir do mapa, se necessário
        derived_ids = category_ids_env
        if not derived_ids and category_keys:
            cat_map = _load_category_map(category_map_file)
            derived_ids = [cat_map[k] for k in category_keys if k in cat_map]
            # se alguma chave não estiver no mapa, apenas é ignorada (logar aviso)

        redmine = RedmineConfig(
            url=os.getenv("REDMINE_URL", "").strip(),
            api_key=os.getenv("REDMINE_API_KEY", "").strip(),
            project_id=os.getenv("REDMINE_PROJECT_ID"),
            updated_since_days=int(os.getenv("REDMINE_UPDATED_SINCE_DAYS", "0")) or None,            
            category_ids=derived_ids or None,
            category_names=category_names or None,
            category_keys=category_keys,
            category_map_file=category_map_file,

        )
        git = GitConfig(
            provider=os.getenv("GIT_PROVIDER", "github").strip().lower(),
            github_token=os.getenv("GITHUB_TOKEN"),
            github_repo=os.getenv("GITHUB_REPO"),
            gitlab_token=os.getenv("GITLAB_TOKEN"),
            gitlab_project_id=os.getenv("GITLAB_PROJECT_ID"),
            gitlab_url=os.getenv("GITLAB_URL"),
            azdo_org_url=os.getenv("AZDO_ORG_URL"),
            azdo_project=os.getenv("AZDO_PROJECT"),
            azdo_pat=os.getenv("AZDO_PAT"),
        )
        app = AppConfig(
            export_dir=os.getenv("EXPORT_DIR", "outputs/tasks"),
            log_dir=os.getenv("LOG_DIR", "logs"),
            state_file=os.getenv("STATE_FILE", "data/state/mapping.json"),
            dry_run=os.getenv("DRY_RUN", "false").lower() == "true",
            schedule_cron=os.getenv("SCHEDULE_CRON") or None,
            timezone=os.getenv("TIMEZONE", "America/Sao_Paulo"),
            export_only=os.getenv("EXPORT_ONLY", "false").lower() == "true",
        )
        if not redmine.url or not redmine.api_key:
            raise ValueError("REDMINE_URL e REDMINE_API_KEY são obrigatórios.")
        return redmine, git, app
    except Exception as e:
        raise RuntimeError(f"[Config] Erro ao carregar configuração: {e}") from e
