import psycopg
from src.models import ResultadoColeta


def processar_resultado(conn: psycopg.Connection, res: ResultadoColeta) -> str:
    with conn.cursor() as cur:
        # 1. Sempre registra o log técnico da execução
        cur.execute(
            """
            INSERT INTO coletas_log (unidade_id, produto_id, status, detalhe)
            VALUES (%s, %s, %s, %s)
            """,
            (res.unidade_id, res.produto_id, res.status, res.detalhe),
        )

        # Se houve erro de rede ou parse, não altera o histórico de preços
        # Se houve erro de rede/parse ou preço inválido (<= 0), não altera o histórico
        if (
            res.status not in ("ok", "sem_estoque")
            or res.preco_efetivo is None
            or res.preco_efetivo <= 0
        ):
            return f"FALHA ({res.status}): {res.detalhe or 'Preço zerado/inválido'}"

        # 2. Busca o último registro histórico conhecido para esta unidade + produto
        cur.execute(
            """
            SELECT preco_efetivo, disponivel
            FROM precos_historico
            WHERE unidade_id = %s AND produto_id = %s
            ORDER BY coletado_em DESC
            LIMIT 1
            """,
            (res.unidade_id, res.produto_id),
        )
        ultimo = cur.fetchone()

        # 3. Insere novo registro apenas se for a primeira coleta ou se mudou preço/estoque
        mudou = (
            ultimo is None
            or ultimo[0] != res.preco_efetivo
            or ultimo[1] != res.disponivel
        )

        if mudou:
            cur.execute(
                """
                INSERT INTO precos_historico
                    (unidade_id, produto_id, preco_normal, preco_promo, preco_efetivo, disponivel)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    res.unidade_id,
                    res.produto_id,
                    res.preco_normal,
                    res.preco_promo,
                    res.preco_efetivo,
                    res.disponivel,
                ),
            )
            anterior_str = f"R$ {ultimo[0]}" if ultimo else "N/A"
            return f"ATUALIZADO: {anterior_str} -> R$ {res.preco_efetivo}"

        return f"SEM ALTERAÇÃO (R$ {res.preco_efetivo})"