from decimal import Decimal, InvalidOperation
import re
from playwright.sync_api import sync_playwright
from src.models import ResultadoColeta
from src.scrapers.base import BaseScraper


class HiperScraper(BaseScraper):
    def __init__(self, unidade: dict):
        super().__init__(unidade)
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)
        self._context = self._browser.new_context(
            locale="pt-BR",
            viewport={"width": 1280, "height": 720},
        )
        # Bloqueia imagens, fontes e trackers para carregar muito mais rápido
        self._context.route(
            re.compile(r"\.(png|jpg|jpeg|webp|gif|svg|woff2?|ttf)(\?.*)?$|google-analytics|googletagmanager|facebook|clarity"),
            lambda route: route.abort(),
        )
        self._page = self._context.new_page()

    def fechar(self):
        self._context.close()
        self._browser.close()
        self._pw.stop()

    def buscar_produto(self, mapeamento: dict) -> ResultadoColeta:
        unidade_id = self.unidade["id"]
        produto_id = mapeamento["produto_id"]
        url = mapeamento["url_produto"]

        try:
            self._page.goto(url, wait_until="domcontentloaded", timeout=20000)
            # Espera aparecer algum "R$" > 0 na tela em vez de sleep fixo
            self._page.wait_for_function(
                """() => /R\\$\\s*(?!0,00)\\d+[\\d.]*,\\d{2}/.test(document.body.innerText)""",
                timeout=8000,
            )
            texto_pagina = self._page.inner_text("body")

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
                    detalhe="Nenhum preço > 0 encontrado",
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