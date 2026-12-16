from decimal import Decimal, InvalidOperation
import re
from bs4 import BeautifulSoup
import httpx
from src.models import ResultadoColeta
from src.scrapers.base import BaseScraper


class FortScraper(BaseScraper):
    def __init__(self, unidade: dict):
        super().__init__(unidade)
        self.client = httpx.Client(
            timeout=20.0,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
            },
        )

    def buscar_produto(self, mapeamento: dict) -> ResultadoColeta:
        unidade_id = self.unidade["id"]
        produto_id = mapeamento["produto_id"]
        url = mapeamento.get("url_produto")

        if not url or url.startswith("URL_"):
            return ResultadoColeta(
                unidade_id=unidade_id,
                produto_id=produto_id,
                status="erro_parse",
                detalhe="URL do produto no Fort não cadastrada",
            )

        try:
            resp = self.client.get(url)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            # Ajuste os seletores após inspecionar o HTML real da página do produto
            preco_promo = self._extrair_preco_seletor(
                soup,
                [
                    "[data-testid='price-offer']",
                    ".price-offer",
                    ".preco-por",
                ],
            )
            preco_normal = self._extrair_preco_seletor(
                soup,
                [
                    "[data-testid='price-list']",
                    ".price-list",
                    ".preco-de",
                    "[data-testid='product-price']",
                    ".product-price",
                ],
            )

            # Fallback inicial: procura padrões como "R$ 3,98" no texto visível
            if preco_normal is None and preco_promo is None:
                valores = self._extrair_precos_regex(soup.get_text(" ", strip=True))
                if valores:
                    # Em muitos layouts promocionais, o menor valor visível é o preço atual/oferta
                    preco_promo = min(valores) if len(valores) > 1 else valores[0]
                    preco_normal = max(valores) if len(valores) > 1 else valores[0]

            if preco_normal is None and preco_promo is None:
                return ResultadoColeta(
                    unidade_id=unidade_id,
                    produto_id=produto_id,
                    status="erro_parse",
                    detalhe="Preço não encontrado no HTML (pode exigir JS ou seletor específico)",
                )

            return ResultadoColeta(
                unidade_id=unidade_id,
                produto_id=produto_id,
                status="ok",
                preco_normal=preco_normal,
                preco_promo=preco_promo,
                disponivel=True,
            )

        except httpx.HTTPError as exc:
            return ResultadoColeta(
                unidade_id=unidade_id,
                produto_id=produto_id,
                status="erro_http",
                detalhe=str(exc),
            )
        except Exception as exc:
            return ResultadoColeta(
                unidade_id=unidade_id,
                produto_id=produto_id,
                status="erro_parse",
                detalhe=str(exc),
            )

    @staticmethod
    def _parse_brl(texto: str) -> Decimal | None:
        match = re.search(r"(\d{1,3}(?:\.\d{3})*,\d{2})", texto)
        if not match:
            return None
        numero = match.group(1).replace(".", "").replace(",", ".")
        try:
            return Decimal(numero)
        except InvalidOperation:
            return None

    def _extrair_preco_seletor(self, soup: BeautifulSoup, seletores: list[str]) -> Decimal | None:
        for seletor in seletores:
            el = soup.select_one(seletor)
            if el:
                valor = self._parse_brl(el.get_text(" ", strip=True))
                if valor is not None:
                    return valor
        return None

    def _extrair_precos_regex(self, texto: str) -> list[Decimal]:
        encontrados: list[Decimal] = []
        for match in re.finditer(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2})", texto):
            numero = match.group(1).replace(".", "").replace(",", ".")
            try:
                encontrados.append(Decimal(numero))
            except InvalidOperation:
                continue
        return encontrados