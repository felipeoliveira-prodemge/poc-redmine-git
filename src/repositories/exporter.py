import os
import json
import csv
from datetime import datetime
from typing import Iterable
from ..models.task import Task

def export_tasks(export_dir: str, tasks: list[Task]) -> tuple[str, str]:
    """
    Exporta a lista de Tasks em JSON e CSV. Retorna caminhos dos arquivos gerados.
    """
    try:
        os.makedirs(export_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = os.path.join(export_dir, f"tasks_{stamp}.json")
        csv_path = os.path.join(export_dir, f"tasks_{stamp}.csv")

        with open(json_path, "w", encoding="utf-8") as f:
            data = [t.__dict__ for t in tasks]
            json.dump(data, f, ensure_ascii=False, indent=2)

        fieldnames = list(tasks[0].__dict__.keys()) if tasks else [
            "id","project","title","description","status","start_date","due_date","assignee","spent_hours"
        ]
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
            writer.writeheader()
            for t in tasks:
                writer.writerow(t.__dict__)

        return json_path, csv_path
    except Exception as e:
        raise RuntimeError(f"[Exporter] Falha ao exportar JSON/CSV: {e}") from e
