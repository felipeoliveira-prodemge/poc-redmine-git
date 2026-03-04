# redmine-sync-git

POC para:
- Buscar **Issues do Redmine** (nome, descrição, status, datas, responsável, horas gastas)
- Exportar **JSON e CSV** localmente
- (Opcional) **Sincronizar** com provedores Git (GitHub/GitLab/Azure DevOps) — pronto para habilitar depois

## Pré-requisitos
- Python 3.11 (sugerido via Anaconda/Miniconda)

## Ambiente (Anaconda)
```powershell
conda create -n redmine-sync-git python=3.11 -y
conda activate redmine-sync-git
pip install -r requirements.txt
```

## Configuração
1. Copie `.env.example` para `.env` e preencha as variáveis:
   - `REDMINE_URL`, `REDMINE_API_KEY`, `REDMINE_PROJECT_ID` (opcional) e `REDMINE_UPDATED_SINCE_DAYS` (recomendado)
   - Para **teste somente exportação**, mantenha `EXPORT_ONLY=true` e `SCHEDULE_CRON=` (vazio)
2. **Não** é necessário configurar provedores Git neste primeiro teste.

## Execução (somente exportação)
```powershell
conda activate redmine-sync-git
python -m src.main
```
Saídas:
- JSON/CSV em `outputs/tasks/`
- Logs em `logs/app.log`

## Habilitar sincronização futura
1. Edite `.env` e defina `EXPORT_ONLY=false`.
2. Defina `GIT_PROVIDER` e as credenciais do provider:
   - GitHub → `GITHUB_TOKEN`, `GITHUB_REPO` e `pip install PyGithub==2.4.0`
   - GitLab → `GITLAB_TOKEN`, `GITLAB_PROJECT_ID`, `GITLAB_URL` (se self-managed) e `pip install python-gitlab>=4,<5`
   - Azure DevOps → `AZDO_*` e implementar (stub pronto)
3. Execute novamente `python -m src.main`.

## Agendamento
- APScheduler: defina `SCHEDULE_CRON` (ex.: `0 2 * * *`) e rode `python -m src.main`.
- Ou use **Windows Task Scheduler** para chamar o script periodicamente (com `SCHEDULE_CRON` vazio).

## Observações
- Todos os arquivos estão em **UTF-8**.
- `mapping.json` mantém o vínculo Redmine→Issue do provider para evitar duplicação.
- Ajuste `CLOSED_STATUSES` nos providers para seu fluxo real do Redmine.
