import random
import time
import psycopg
from src.engine import processar_resultado
from src.scrapers.fort import FortScraper
from src.scrapers.hiper import HiperScraper

DB_DSN = "postgresql://app_user:app_password@localhost:5432/comparador_fln"

SCRAPERS = {
    "fort": FortScraper,
    "hiper": HiperScraper,
}


def main():
    with psycopg.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.nome, u.cep, u.codigo_loja_externo, m.id, m.slug
                FROM unidades u
                JOIN mercados m ON m.id = u.mercado_id
                WHERE u.ativo = TRUE
                """
            )
            unidades = cur.fetchall()

        for u_id, u_nome, cep, cod_loja, m_id, slug in unidades:
            scraper_cls = SCRAPERS.get(slug)
            if not scraper_cls:
                continue

            scraper = scraper_cls({"id": u_id, "cep": cep, "codigo_loja_externo": cod_loja})

            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT pm.produto_id, p.nome_padrao, pm.sku_externo, pm.url_produto, pm.termo_busca
                    FROM produto_mapeamentos pm
                    JOIN produtos p ON p.id = pm.produto_id
                    WHERE pm.mercado_id = %s
                    """,
                    (m_id,),
                )
                mapeamentos = cur.fetchall()

            print(f"\n=== {u_nome} ({cep}) ===")
            for prod_id, nome_padrao, sku, url, termo in mapeamentos:
                res = scraper.buscar_produto(
                    {
                        "produto_id": prod_id,
                        "sku_externo": sku,
                        "url_produto": url,
                        "termo_busca": termo,
                    }
                )
                status_msg = processar_resultado(conn, res)
                conn.commit()
                print(f"- {nome_padrao}: {status_msg}")

                # Pausa aleatória para não sobrecarregar o servidor
                time.sleep(random.uniform(1.5, 3.5))

            if hasattr(scraper, "fechar"):
                scraper.fechar()


if __name__ == "__main__":
    main()