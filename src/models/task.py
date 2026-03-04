from dataclasses import dataclass
from typing import Optional

@dataclass
class Task:
    """
    Modelo canônico da tarefa (Issue) vinda do Redmine para exportação/sincronização.
    """
    id: int
    project: str
    title: str
    description: str
    status: str
    start_date: Optional[str]   # ISO (yyyy-mm-dd) ou None
    due_date: Optional[str]     # ISO (yyyy-mm-dd) ou None
    assignee: Optional[str]
    spent_hours: float

    @staticmethod
    def from_redmine_issue(issue) -> "Task":
        """
        Converte um objeto issue do python-redmine em Task.
        """
        try:
            title = getattr(issue, "subject", "") or f"Issue {issue.id}"
            description = getattr(issue, "description", "") or ""
            status = getattr(getattr(issue, "status", None), "name", "Unknown")
            start_date = getattr(issue, "start_date", None)
            due_date = getattr(issue, "due_date", None)
            assignee = getattr(getattr(issue, "assigned_to", None), "name", None)
            project = getattr(getattr(issue, "project", None), "name", "Unknown")
            spent_hours = float(getattr(issue, "spent_hours", 0.0) or 0.0)

            if start_date:
                start_date = str(start_date)
            if due_date:
                due_date = str(due_date)

            return Task(
                id=int(issue.id),
                project=project,
                title=title,
                description=description,
                status=status,
                start_date=start_date,
                due_date=due_date,
                assignee=assignee,
                spent_hours=spent_hours
            )
        except Exception as e:
            raise RuntimeError(f"[Task] Erro ao converter issue {getattr(issue, 'id', '?')}: {e}") from e
