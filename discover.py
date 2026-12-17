import re
import psycopg
from src.discovery import vincular_ou_sugerir

DB_DSN = "postgresql://app_user:app_password@localhost:5432/comparador_fln"
TERMOS = ["cenoura", "arroz 5kg", "leite integral 1l"]


def extrair_sku_da_url(url: str) -> str | None:
    # Exemplo para /produtos/7746475/cenoura-kg ou SKU numérico no caminho
    m = re.search(r"/produtos/(\d+)/", url)
    if m:
        return m.group(1)
    m = re.search(r"[-/](\d{4,})(?:[/?#]|$)", url)
    return m.group(1) if m else None


def registrar_descobertos(conn: psycopg.Connection, unidade_id: int, mercado_id: int, termo: str, itens: list[dict]):
    for item in itens:
        sku = item.get("sku") or extrair_sku_da_url(item["url"])
        if not sku:
            continue

        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO catalogo_descoberto
                    (unidade_id, mercado_id, termo_origem, sku_externo, nome_bruto, url_produto, ean, preco_visto)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (mercado_id, sku_externo) DO UPDATE SET
                    nome_bruto = EXCLUDED.nome_bruto,
                    url_produto = EXCLUDED.url_produto,
                    preco_visto = COALESCE(EXCLUDED.preco_visto, catalogo_descoberto.preco_visto),
                    descoberto_em = NOW()
                """,
                (
                    unidade_id,
                    mercado_id,
                    termo,
                    sku,
                    item["nome"],
                    item["url"],
                    item.get("ean"),
                    item.get("preco"),
                ),
            )

        status = vincular_ou_sugerir(
            conn,
            mercado_id=mercado_id,
            sku=sku,
            nome_bruto=item["nome"],
            url=item["url"],
            ean=item.get("ean"),
        )
        print(f"  [{sku}] {item['nome']} -> {status}")


def main():
    with psycopg.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.nome, m.id, m.slug
                FROM unidades u
                JOIN mercados m ON m.id = u.mercado_id
                WHERE u.ativo = TRUE
                """
            )
            unidades = cur.fetchall()

        for u_id, u_nome, m_id, slug in unidades:
            print(f"\n=== Descoberta: {u_nome} ({slug}) ===")
            for termo in TERMOS:
                # Implemente buscar_termo(termo) em cada scraper retornando:
                # [{"sku": ..., "nome": ..., "url": ..., "preco": ..., "ean": ...}]
                itens: list[dict] = []
                registrar_descobertos(conn, u_id, m_id, termo, itens)
                conn.commit()


if __name__ == "__main__":
    main()