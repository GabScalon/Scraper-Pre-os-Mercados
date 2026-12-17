import re
import unicodedata
import psycopg
from rapidfuzz import fuzz


def normalizar_nome(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"\b(kg|gr|g|ml|l|un|und|unidade|pacote|pct)\b", " ", texto)
    texto = re.sub(r"[^a-z0-9\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def vincular_ou_sugerir(conn: psycopg.Connection, mercado_id: int, sku: str, nome_bruto: str, url: str, ean: str | None = None) -> str:
    with conn.cursor() as cur:
        # 1. Já existe mapeamento para esse mercado + SKU?
        cur.execute(
            "SELECT produto_id FROM produto_mapeamentos WHERE mercado_id = %s AND sku_externo = %s",
            (mercado_id, sku),
        )
        existente = cur.fetchone()
        if existente:
            return "ja_mapeado"

        produto_id = None

        # 2. Match exato por EAN
        if ean:
            cur.execute("SELECT id FROM produtos WHERE ean = %s", (ean,))
            row = cur.fetchone()
            if row:
                produto_id = row[0]

        # 3. Match por similaridade de nome normalizado
        if produto_id is None:
            cur.execute("SELECT id, nome_padrao FROM produtos")
            candidatos = cur.fetchall()
            alvo = normalizar_nome(nome_bruto)
            melhor_score = 0.0
            melhor_id = None

            for p_id, nome_padrao in candidatos:
                score = fuzz.token_set_ratio(alvo, normalizar_nome(nome_padrao))
                if score > melhor_score:
                    melhor_score = score
                    melhor_id = p_id

            if melhor_id is not None and melhor_score >= 90.0:
                produto_id = melhor_id

        if produto_id is not None:
            cur.execute(
                """
                INSERT INTO produto_mapeamentos (produto_id, mercado_id, sku_externo, url_produto, termo_busca)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (produto_id, mercado_id) DO NOTHING
                """,
                (produto_id, mercado_id, sku, url, nome_bruto[:150]),
            )
            cur.execute(
                """
                UPDATE catalogo_descoberto
                SET status_match = 'vinculado', produto_id = %s
                WHERE mercado_id = %s AND sku_externo = %s
                """,
                (produto_id, mercado_id, sku),
            )
            return f"vinculado:{produto_id}"

        return "pendente_revisao"