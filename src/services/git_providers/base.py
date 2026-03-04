from abc import ABC, abstractmethod

class GitProvider(ABC):
    """
    Strategy/Adapter: provê interface comum para sincronizar Tasks em diferentes provedores Git.
    """
    def __init__(self, logger):
        self.logger = logger

    @abstractmethod
    def upsert_issue(self, task, mapping: dict | None) -> dict:
        """
        Cria ou atualiza uma issue com base na Task.
        Retorna um dicionário de mapeamento (ex.: número/iid da issue no provider).
        """
        raise NotImplementedError

    @abstractmethod
    def close_issue_if_needed(self, task, mapping: dict | None) -> dict | None:
        """
        Se a Task estiver em estado 'fechado/concluído', fecha a issue correspondente no provider (se aplicável).
        Retorna o mapeamento atualizado (ou None).
        """
        raise NotImplementedError
