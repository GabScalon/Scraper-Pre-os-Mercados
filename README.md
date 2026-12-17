# Busca-preço — Comparador de Preços de Supermercados (Florianópolis)

MVP de coleta, histórico e comparação de preços entre supermercados de Florianópolis (**Fort Atacadista** e **Hiper Select**), construído com Python, Playwright, `httpx`, FastAPI e PostgreSQL.

## Estrutura do projeto

```text
.
├── api.py                  # API FastAPI + servidor do frontend
├── busca_preco.html        # Interface web responsiva (Tailwind CSS)
├── discover.py             # Fluxo de descoberta de novos produtos por termo
├── docker-compose.yml      # Banco PostgreSQL 16 (container comparador_fln_db)
├── run_daily.py            # Rotina principal de coleta de preços
├── sql/
│   └── init.sql            # Schema inicial do banco e seeds de mercados
└── src/
    ├── discovery.py        # Normalização de nomes e matching (EAN / rapidfuzz)
    ├── engine.py           # Persistência orientada a eventos e log de coletas
    ├── models.py           # Modelo ResultadoColeta (Pydantic)
    └── scrapers/
        ├── base.py         # Interface BaseScraper
        ├── fort.py         # Scraper Fort Atacadista (httpx + BeautifulSoup)
        └── hiper.py        # Scraper Hiper Select (Playwright com sessão persistente)
```

## Pré-requisitos

- **Docker** e **Docker Compose**
- **Python 3.11+**
- **uv** (ou `pip`)

## Configuração do ambiente

1. Suba o banco PostgreSQL:
   ```powershell
   docker compose up -d
   ```

2. Instale as dependências no ambiente virtual:
   ```powershell
   uv pip install fastapi uvicorn psycopg[binary] pydantic httpx beautifulsoup4 playwright rapidfuzz
   playwright install chromium
   ```

3. Crie a tabela de staging para descoberta automática (`catalogo_descoberto`), caso ainda não exista:
   ```powershell
   docker exec -i comparador_fln_db psql -U app_user -d comparador_fln -c "CREATE TABLE IF NOT EXISTS catalogo_descoberto (id BIGSERIAL PRIMARY KEY, unidade_id INT NOT NULL REFERENCES unidades(id), mercado_id INT NOT NULL REFERENCES mercados(id), termo_origem VARCHAR(150), sku_externo VARCHAR(100), nome_bruto VARCHAR(255) NOT NULL, url_produto TEXT NOT NULL, ean VARCHAR(20), preco_visto NUMERIC(10, 2), status_match VARCHAR(30) NOT NULL DEFAULT 'pendente', produto_id INT REFERENCES produtos(id), descoberto_em TIMESTAMPTZ NOT NULL DEFAULT NOW(), UNIQUE (mercado_id, sku_externo));"
   ```

## Banco de dados

O schema em `sql/init.sql` define as tabelas:

- `mercados` — redes suportadas (`fort`, `hiper`).
- `unidades` — lojas físicas/regiões com CEP e `codigo_loja_externo` (ex.: `145` no Fort Campeche, `1573` no Hiper Select Loja 07).
- `produtos` — catálogo canônico de produtos comparados.
- `produto_mapeamentos` — vínculo `(produto_id, mercado_id)` para `sku_externo`, `url_produto` e `termo_busca`.
- `precos_historico` — histórico baseado em eventos (insere novo registro apenas quando há mudança de `preco_efetivo` ou disponibilidade).
- `coletas_log` — registro técnico de cada tentativa (`ok`, `sem_estoque`, `erro_http`, `erro_parse`).
- `catalogo_descoberto` — fila de staging para SKUs encontrados automaticamente antes de virarem produtos canônicos.

A conexão padrão usada nos scripts é:
```text
postgresql://app_user:app_password@localhost:5432/comparador_fln
```

## Como usar

### 1. Executar a coleta diária
```powershell
python run_daily.py
```
O script percorre todas as unidades ativas, coleta os itens mapeados em `produto_mapeamentos`, grava o log em `coletas_log` e atualiza `precos_historico` somente quando o preço ou a disponibilidade mudam (ignorando valores `<= 0`).

### 2. Executar a descoberta automática
```powershell
python discover.py
```
Pesquisa os termos definidos em `TERMOS`, salva os resultados em `catalogo_descoberto` e tenta vinculá-los automaticamente a `produtos` via `EAN` ou similaridade de nome (`rapidfuzz` >= 90%).

### 3. Subir a API e o site Busca-preço
```powershell
uvicorn api:app --reload --port 8000
```
Acesse **`http://localhost:8000`** no navegador (não é necessário usar o Live Server/Go Live).

## Endpoints da API

- `GET /` — serve o frontend `busca_preco.html`.
- `GET /api/produtos?q=&categoria=` — lista os produtos com o menor preço, unidade mais barata, economia estimada e ranking de ofertas em ordem crescente.
- `GET /api/produtos/{produto_id}/precos` — retorna o detalhe de preços de um produto específico.