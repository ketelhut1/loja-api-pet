# API PetsFriendly (Best-Sellers de Gatos)

API pronta para servir os produtos mais vendidos do nicho de gatos, com:

- cache de leitura
- endpoint para home da loja
- endpoint de cards para frontend
- sincronização mock e sincronização por feed externo (AliExpress/DSers-ready)
- proteção por `x-api-key` nos endpoints de sync

## Como rodar

1. Instale dependências:

```bash
python -m pip install -r requirements.txt
```

2. Configure variáveis de ambiente:

- Copie `.env.example` para `.env`
- Defina `API_KEY` com uma chave forte
- Defina `ALIEXPRESS_FEED_URL` para sincronização real
- Opcional: configure autenticação do feed:
  - `ALIEXPRESS_AUTH_MODE=none|bearer|x-api-key`
  - `ALIEXPRESS_AUTH_TOKEN=...`

3. Inicie a API:

```bash
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. Abra a documentação:

- Swagger: `http://localhost:8000/docs`
- Redoc: `http://localhost:8000/redoc`

## Endpoints principais

- `GET /health`
- `GET /api/v1/store/home`
- `GET /api/v1/frontend/cards`
- `GET /api/v1/products`
- `GET /api/v1/products/ali/cats/best-sellers`
- `GET /api/v1/products/{product_id}`
- `POST /api/v1/sync/mock-ali` (protegido por `x-api-key`)
- `POST /api/v1/sync/aliexpress` (protegido por `x-api-key`)
- `POST /api/v1/sync/push` (protegido por `x-api-key`, recebe JSON direto)

## Exemplos

Mais vendidos (top 10):

```bash
curl "http://localhost:8000/api/v1/products/ali/cats/best-sellers?limit=10"
```

Filtrar por vendas mínimas:

```bash
curl "http://localhost:8000/api/v1/products?category=cats&min_sales=7000&limit=20"
```

Home da loja (cards prontos para frontend):

```bash
curl "http://localhost:8000/api/v1/store/home?limit=8"
```

Cards simplificados (frontend):

```bash
curl "http://localhost:8000/api/v1/frontend/cards?limit=12"
```

Sincronizar com API key:

```bash
curl -X POST "http://localhost:8000/api/v1/sync/mock-ali" -H "x-api-key: troque-essa-chave-forte"
```

## Integração real DSers/AliExpress

Defina `ALIEXPRESS_FEED_URL` com um endpoint JSON seu (ou middleware DSers).

Formato aceito do feed:

- Array: `[ { ...produto... } ]`
- Objeto: `{ "products": [ { ...produto... } ] }`

Campos flexíveis suportados:

- `id` ou `product_id` ou `item_id`
- `title` ou `product_title` ou `name`
- `price_brl` ou `price` ou `sale_price`
- `monthly_sales` ou `sales` ou `sold` ou `orders`
- `image_url` ou `image`
- `product_url` ou `url`

Executar sync real:

```bash
curl -X POST "http://localhost:8000/api/v1/sync/aliexpress" -H "x-api-key: SUA_CHAVE"
```

Sync por push (webhook/automacao):

```bash
curl -X POST "http://localhost:8000/api/v1/sync/push" \
  -H "Content-Type: application/json" \
  -H "x-api-key: SUA_CHAVE" \
  -d "{\"products\":[{\"product_id\":\"a1\",\"name\":\"Brinquedo de Pena\",\"sale_price\":49.9,\"orders\":1200,\"category\":\"cats\",\"image\":\"https://...\",\"url\":\"https://...\"}]}"
```

## Wix (frontend) pronto

Arquivo de exemplo para pagina inicial:

- `wix/home-page.js`

Cole no Velo da Home e ajuste os IDs dos componentes do seu repeater.

Referência de conta:

- DSers Account Center: https://accounts.dsers.com/accounts/
