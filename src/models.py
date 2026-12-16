from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel


class ResultadoColeta(BaseModel):
    unidade_id: int
    produto_id: int
    status: str  # 'ok', 'sem_estoque', 'erro_http', 'erro_parse'
    preco_normal: Optional[Decimal] = None
    preco_promo: Optional[Decimal] = None
    disponivel: bool = True
    detalhe: Optional[str] = None
    coletado_em: datetime = datetime.now()

    @property
    def preco_efetivo(self) -> Optional[Decimal]:
        if self.preco_promo and self.preco_promo > 0:
            return self.preco_promo
        return self.preco_normal