from decimal import Decimal, InvalidOperation
import re
from playwright.sync_api import sync_playwright
from src.models import ResultadoColeta
from src.scrapers.base import BaseScraper


class HiperScraper(BaseScraper):
    def buscar_produto(self, mapeamento: dict) -> ResultadoColeta:
        unidade_id = self.unidade["id"]
        produto_id = mapeamento["produto_id"]
        url = mapeamento["url_produto"]

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    locale="pt-BR",
                    viewport={"width": 1366, "height": 768},
                )
                page = context.new_page()
                page.goto(url, wait_until="networkidle", timeout=35000)

                # Aguarda um pouco para o SPA do Osuper hidratar o preço do produto
                page.wait_for_timeout(2500)
                texto_pagina = page.inner_text("body")
                browser.close()

            # Filtra valores monetários > 0 (ignora R$ 0,00 do carrinho vazio)
            valores = []
            for match in re.finditer(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2})", texto_pagina):
                numero = match.group(1).replace(".", "").replace(",", ".")
                try:
                    val = Decimal(numero)
                    if val > 0:
                        valores.append(val)
                except InvalidOperation:
                    continue

            if not valores:
                return ResultadoColeta(
                    unidade_id=unidade_id,
                    produto_id=produto_id,
                    status="erro_parse",
                    detalhe="Nenhum preço > 0 encontrado (pode exigir seleção de CEP/loja no modal)",
                )

            return ResultadoColeta(
                unidade_id=unidade_id,
                produto_id=produto_id,
                status="ok",
                preco_normal=valores[0],
                disponivel=True,
            )

        except Exception as exc:
            return ResultadoColeta(
                unidade_id=unidade_id,
                produto_id=produto_id,
                status="erro_parse",
                detalhe=str(exc),
            )