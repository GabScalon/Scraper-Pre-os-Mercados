from abc import ABC, abstractmethod
from src.models import ResultadoColeta


class BaseScraper(ABC):
    def __init__(self, unidade: dict):
        self.unidade = unidade  # contém id, cep, codigo_loja_externo

    @abstractmethod
    def buscar_produto(self, mapeamento: dict) -> ResultadoColeta:
        """Recebe dados de produto_mapeamentos e retorna ResultadoColeta."""
        raise NotImplementedError