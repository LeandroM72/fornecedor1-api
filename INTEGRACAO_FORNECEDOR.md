# Integracao Fornecedor - CalcinhaShop API

Este ficheiro e para ligares a tua interface de fornecedor ao backend da CalcinhaShop.

## 1. Dados da API

```js
const API_URL = 'https://trabalho-isi-production.up.railway.app';
const API_KEY = 'CalcinhaShop2026';
```

Em todas as chamadas protegidas, usa estes headers:

```js
const headers = {
  'Content-Type': 'application/json',
  'X-API-Key': API_KEY
};
```

## 2. Testar se a API esta online

```js
async function testarApi() {
  const response = await fetch(`${API_URL}/api/health`);
  const data = await response.json();

  console.log('Estado da API:', data);
  return data;
}

testarApi();
```

Resposta esperada:

```json
{
  "status": "ok",
  "service": "calcinashop-api"
}
```

## 3. Buscar stock

Usa isto para carregar todos os produtos e mostrar stock na pagina do fornecedor.

```js
async function buscarStock() {
  const response = await fetch(`${API_URL}/api/stock`);

  if (!response.ok) {
    throw new Error('Erro ao carregar stock');
  }

  const produtos = await response.json();
  console.log('Produtos:', produtos);

  return produtos;
}
```

Exemplo de uso numa tabela HTML:

```html
<table>
  <thead>
    <tr>
      <th>ID</th>
      <th>Produto</th>
      <th>SKU</th>
      <th>Marca</th>
      <th>Tamanho</th>
      <th>Stock</th>
      <th>Preco</th>
      <th>Estado</th>
    </tr>
  </thead>
  <tbody id="stock-table"></tbody>
</table>

<script>
const API_URL = 'https://trabalho-isi-production.up.railway.app';

async function buscarStock() {
  const response = await fetch(`${API_URL}/api/stock`);

  if (!response.ok) {
    throw new Error('Erro ao carregar stock');
  }

  return await response.json();
}

function renderStock(produtos) {
  const tbody = document.getElementById('stock-table');

  tbody.innerHTML = produtos.map((produto) => `
    <tr>
      <td>${produto.id}</td>
      <td>${produto.nome}</td>
      <td>${produto.sku}</td>
      <td>${produto.marca || ''}</td>
      <td>${produto.tamanho || ''}</td>
      <td>${produto.stock}</td>
      <td>${Number(produto.preco).toFixed(2)} EUR</td>
      <td>${produto.estado}</td>
    </tr>
  `).join('');
}

async function iniciarStock() {
  try {
    const produtos = await buscarStock();
    renderStock(produtos);
  } catch (error) {
    console.error(error);
    alert('Nao foi possivel carregar o stock.');
  }
}

iniciarStock();
</script>
```

## 4. Buscar um produto especifico

```js
async function buscarProduto(produtoId) {
  const response = await fetch(`${API_URL}/api/stock/${produtoId}`);

  if (!response.ok) {
    throw new Error('Produto nao encontrado');
  }

  const produto = await response.json();
  console.log('Produto:', produto);

  return produto;
}

buscarProduto(1);
```

## 5. Buscar vendas

Usa isto se o fornecedor precisar de ver historico de vendas/pedidos.

```js
async function buscarVendas() {
  const response = await fetch(`${API_URL}/api/vendas`);

  if (!response.ok) {
    throw new Error('Erro ao carregar vendas');
  }

  const vendas = await response.json();
  console.log('Vendas:', vendas);

  return vendas;
}
```

Exemplo de resposta:

```json
[
  {
    "id": 1,
    "cliente_nome": "Joao Silva",
    "cliente_email": "joao@email.com",
    "pedido_externo": "PEDIDO-123",
    "total": "299.80",
    "data_hora": "2026-05-25T20:30:00",
    "produtos": "Nike Air Max 270, Puma Suede Classic"
  }
]
```

## 6. Registar uma compra

Este endpoint e usado quando uma loja/site externo vende produtos da CalcinhaShop.

```js
async function registarCompra() {
  const response = await fetch(`${API_URL}/api/compra`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-API-Key': API_KEY,
      'X-Idempotency-Key': 'PEDIDO-UNICO-123'
    },
    body: JSON.stringify({
      cliente_nome: 'Maria Silva',
      cliente_email: 'maria@email.com',
      pedido_externo: 'PEDIDO-UNICO-123',
      itens: [
        { produto_id: 1, quantidade: 1 },
        { produto_id: 4, quantidade: 2 }
      ]
    })
  });

  const data = await response.json();

  if (!response.ok) {
    console.error('Erro na compra:', data);
    throw new Error(data.erro || 'Erro ao registar compra');
  }

  console.log('Compra registada:', data);
  return data;
}
```

Notas:

- `produto_id` tem de existir no stock.
- `quantidade` tem de ser um numero inteiro maior que 0.
- Se nao houver stock suficiente, a API responde com erro `409`.
- `X-Idempotency-Key` evita compras duplicadas se o mesmo pedido for enviado duas vezes.

## 7. WebSocket - notificacoes em tempo real

Adicionar no HTML:

```html
<script src="https://cdn.socket.io/4.7.2/socket.io.min.js"></script>
```

Depois ligar ao backend:

```js
const API_URL = 'https://trabalho-isi-production.up.railway.app';
const socket = io(API_URL, {
  transports: ['websocket', 'polling']
});

socket.on('connect', () => {
  console.log('Ligado ao WebSocket da CalcinhaShop');
});

socket.on('disconnect', () => {
  console.log('Desligado do WebSocket da CalcinhaShop');
});

socket.on('nova_compra', (data) => {
  console.log('Nova compra:', data);

  // Aqui podes atualizar a tabela de vendas ou stock na interface.
});

socket.on('alerta_stock', (data) => {
  console.log('Alerta de stock:', data);

  // Exemplo:
  alert(`${data.nome} esta com stock baixo: ${data.stock_restante} unidade(s)`);
});
```

## 8. Exemplo minimo completo

Este exemplo mostra stock e atualiza quando houver nova compra.

```html
<!DOCTYPE html>
<html lang="pt">
<head>
  <meta charset="UTF-8">
  <title>Fornecedor - CalcinhaShop</title>
  <script src="https://cdn.socket.io/4.7.2/socket.io.min.js"></script>
</head>
<body>
  <h1>Painel Fornecedor</h1>

  <button onclick="carregarStock()">Atualizar stock</button>

  <table border="1" cellpadding="8">
    <thead>
      <tr>
        <th>ID</th>
        <th>Produto</th>
        <th>SKU</th>
        <th>Marca</th>
        <th>Tamanho</th>
        <th>Stock</th>
        <th>Preco</th>
        <th>Estado</th>
      </tr>
    </thead>
    <tbody id="stock-table"></tbody>
  </table>

  <script>
    const API_URL = 'https://trabalho-isi-production.up.railway.app';

    async function carregarStock() {
      try {
        const response = await fetch(`${API_URL}/api/stock`);

        if (!response.ok) {
          throw new Error('Erro ao carregar stock');
        }

        const produtos = await response.json();
        const tbody = document.getElementById('stock-table');

        tbody.innerHTML = produtos.map((produto) => `
          <tr>
            <td>${produto.id}</td>
            <td>${produto.nome}</td>
            <td>${produto.sku}</td>
            <td>${produto.marca || ''}</td>
            <td>${produto.tamanho || ''}</td>
            <td>${produto.stock}</td>
            <td>${Number(produto.preco).toFixed(2)} EUR</td>
            <td>${produto.estado}</td>
          </tr>
        `).join('');
      } catch (error) {
        console.error(error);
        alert('Nao foi possivel carregar o stock.');
      }
    }

    const socket = io(API_URL, {
      transports: ['websocket', 'polling']
    });

    socket.on('nova_compra', () => {
      carregarStock();
    });

    socket.on('alerta_stock', (data) => {
      alert(`${data.nome} esta com stock baixo: ${data.stock_restante} unidade(s)`);
    });

    carregarStock();
  </script>
</body>
</html>
```

## 9. O que ainda nao existe no backend

Neste momento a API permite:

- consultar stock;
- consultar vendas;
- registar compras externas;
- receber notificacoes em tempo real.

Ainda nao existe endpoint para o fornecedor:

- criar produtos;
- atualizar precos;
- repor stock;
- criar pedidos formais de reposicao.

Se for necessario, o Pedro tem de adicionar esses endpoints ao `app.py`.
