CREATE TABLE IF NOT EXISTS mercados (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(50) UNIQUE NOT NULL,      -- 'fort', 'hiper'
    nome VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS unidades (
    id SERIAL PRIMARY KEY,
    mercado_id INT NOT NULL REFERENCES mercados(id),
    nome VARCHAR(120) NOT NULL,            -- Ex: 'Fort Atacadista Campeche'
    bairro VARCHAR(100) NOT NULL,
    cep VARCHAR(9) NOT NULL,               -- Ex: '88063-000'
    codigo_loja_externo VARCHAR(100),      -- ID/seller/sc usado pela API do site
    ativo BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS produtos (
    id SERIAL PRIMARY KEY,
    nome_padrao VARCHAR(200) NOT NULL,     -- Ex: 'Arroz Branco Tipo 1 5kg'
    ean VARCHAR(20) UNIQUE,                -- Código de barras quando disponível
    categoria VARCHAR(80)
);

-- Mapeia cada produto canônico para a URL/SKU específico de cada mercado
CREATE TABLE IF NOT EXISTS produto_mapeamentos (
    id SERIAL PRIMARY KEY,
    produto_id INT NOT NULL REFERENCES produtos(id),
    mercado_id INT NOT NULL REFERENCES mercados(id),
    sku_externo VARCHAR(100),
    url_produto TEXT,
    termo_busca VARCHAR(150),
    UNIQUE (produto_id, mercado_id)
);

-- Histórico de preços (insere apenas quando há mudança de preço/disponibilidade)
CREATE TABLE IF NOT EXISTS precos_historico (
    id BIGSERIAL PRIMARY KEY,
    unidade_id INT NOT NULL REFERENCES unidades(id),
    produto_id INT NOT NULL REFERENCES produtos(id),
    preco_normal NUMERIC(10, 2),
    preco_promo NUMERIC(10, 2),
    preco_efetivo NUMERIC(10, 2) NOT NULL,
    disponivel BOOLEAN NOT NULL DEFAULT TRUE,
    coletado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_precos_unidade_produto_data
    ON precos_historico (unidade_id, produto_id, coletado_em DESC);

-- Log de execuções para detectar falhas de scraping sem confundir com preço zero
CREATE TABLE IF NOT EXISTS coletas_log (
    id BIGSERIAL PRIMARY KEY,
    unidade_id INT NOT NULL REFERENCES unidades(id),
    produto_id INT NOT NULL REFERENCES produtos(id),
    status VARCHAR(30) NOT NULL,           -- 'ok', 'sem_estoque', 'erro_http', 'erro_parse'
    detalhe TEXT,
    executado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Dados iniciais de exemplo
INSERT INTO mercados (slug, nome) VALUES
    ('fort', 'Fort Atacadista'),
    ('hiper', 'Hiper Select')
ON CONFLICT (slug) DO NOTHING;