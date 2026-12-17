from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import psycopg
from psycopg.rows import dict_row

DB_DSN = "postgresql://app_user:app_password@localhost:5432/comparador_fln"

app = FastAPI(title="Busca-preço API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return FileResponse("busca_preco.html")


@app.get("/api/produtos")
def listar_produtos(q: str = Query(default=""), categoria: str = Query(default="")):
    sql = """
    WITH ultimos_precos AS (
        SELECT DISTINCT ON (h.unidade_id, h.produto_id)
            h.produto_id,
            h.unidade_id,
            h.preco_normal,
            h.preco_promo,
            h.preco_efetivo,
            h.disponivel,
            h.coletado_em,
            u.nome AS unidade_nome,
            u.bairro,
            m.nome AS mercado_nome,
            m.slug AS mercado_slug
        FROM precos_historico h
        JOIN unidades u ON u.id = h.unidade_id
        JOIN mercados m ON m.id = u.mercado_id
        WHERE u.ativo = TRUE
        ORDER BY h.unidade_id, h.produto_id, h.coletado_em DESC
    )
    SELECT
        p.id,
        p.nome_padrao AS nome,
        COALESCE(p.categoria, 'Geral') AS categoria,
        COALESCE(
            json_agg(
                json_build_object(
                    'unidade_id', up.unidade_id,
                    'mercado', up.mercado_nome,
                    'unidade', up.unidade_nome,
                    'bairro', up.bairro,
                    'preco_normal', up.preco_normal,
                    'preco_promo', up.preco_promo,
                    'preco_efetivo', up.preco_efetivo,
                    'disponivel', up.disponivel,
                    'coletado_em', up.coletado_em
                ) ORDER BY up.preco_efetivo ASC
            ) FILTER (WHERE up.preco_efetivo IS NOT NULL),
            '[]'::json
        ) AS ofertas
    FROM produtos p
    LEFT JOIN ultimos_precos up ON up.produto_id = p.id
    WHERE (%s = '' OR p.nome_padrao ILIKE %s OR COALESCE(p.categoria, '') ILIKE %s)
      AND (%s = '' OR COALESCE(p.categoria, '') ILIKE %s)
    GROUP BY p.id, p.nome_padrao, p.categoria
    ORDER BY p.nome_padrao ASC;
    """
    like_q = f"%{q.strip()}%"
    like_cat = f"%{categoria.strip()}%"
    with psycopg.connect(DB_DSN, row_factory=dict_row) as conn:
        rows = conn.execute(sql, (q.strip(), like_q, like_q, categoria.strip(), like_cat)).fetchall()

    resultado = []
    for r in rows:
        ofertas = r["ofertas"] or []
        precos = [float(o["preco_efetivo"]) for o in ofertas if o.get("disponivel", True)]
        menor = min(precos) if precos else None
        maior = max(precos) if precos else None
        melhor = ofertas[0] if ofertas else None
        resultado.append({
            "id": r["id"],
            "nome": r["nome"],
            "categoria": r["categoria"],
            "menor_preco": menor,
            "maior_preco": maior,
            "economia": round(maior - menor, 2) if (menor is not None and maior is not None) else 0.0,
            "mais_barato_em": f"{melhor['mercado']} — {melhor['unidade']}" if melhor else "Sem coleta",
            "ofertas": ofertas,
        })
    return resultado


@app.get("/api/produtos/{produto_id}/precos")
def precos_produto(produto_id: int):
    itens = [p for p in listar_produtos() if p["id"] == produto_id]
    if not itens:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    return itens[0]