<?php
require_once __DIR__ . '/config.php';

header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, X-API-Key');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(204);
    exit;
}

$method   = $_SERVER['REQUEST_METHOD'];
$endpoint = $_GET['endpoint'] ?? '';
$id       = isset($_GET['id']) ? (int)$_GET['id'] : null;
$body     = json_decode(file_get_contents('php://input'), true) ?? [];

function resposta(mixed $dados, int $status = 200): never {
    http_response_code($status);
    echo json_encode($dados, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function erro(string $msg, int $status = 400): never {
    resposta(['erro' => $msg], $status);
}

try {
    $db = getDB();

    switch ($endpoint) {

        // ══════════════════════════════════════════════
        //  STOCK / PRODUTOS
        // ══════════════════════════════════════════════
        case 'stock':
            if ($method === 'GET') {
                if ($id) {
                    $stmt = $db->prepare('SELECT * FROM produtos WHERE id = ?');
                    $stmt->execute([$id]);
                    $produto = $stmt->fetch();
                    if (!$produto) erro('Produto não encontrado', 404);
                    resposta($produto);
                }

                $where  = '';
                $params = [];

                if (!empty($_GET['marca'])) {
                    $where    = 'WHERE marca = ?';
                    $params[] = $_GET['marca'];
                }
                if (!empty($_GET['estado'])) {
                    $where    = $where ? $where . ' AND estado = ?' : 'WHERE estado = ?';
                    $params[] = $_GET['estado'];
                }

                $stmt = $db->prepare("SELECT * FROM produtos $where ORDER BY nome, tamanho");
                $stmt->execute($params);
                resposta($stmt->fetchAll());
            }

            if ($method === 'POST') {
                $campos = ['nome','sku','marca','tamanho','stock','preco'];
                foreach ($campos as $c) {
                    if (!isset($body[$c]) || $body[$c] === '') erro("Campo obrigatório em falta: $c");
                }

                $stock  = (int)$body['stock'];
                $estado = $stock === 0 ? 'esgotado' : ($stock <= 10 ? 'stock_baixo' : 'disponivel');

                $stmt = $db->prepare('
                    INSERT INTO produtos (nome, sku, marca, tamanho, stock, preco, estado)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ');
                $stmt->execute([
                    $body['nome'], $body['sku'], $body['marca'] ?? null,
                    $body['tamanho'] ?? null, $stock,
                    (float)$body['preco'], $estado
                ]);
                $novo = $db->prepare('SELECT * FROM produtos WHERE id = ?');
                $novo->execute([$db->lastInsertId()]);
                resposta($novo->fetch(), 201);
            }

            if ($method === 'PUT' && $id) {
                $updates = [];
                $params  = [];
                $permitidos = ['nome','sku','marca','tamanho','stock','preco'];
                foreach ($permitidos as $campo) {
                    if (array_key_exists($campo, $body)) {
                        $updates[] = "$campo = ?";
                        $params[]  = $body[$campo];
                    }
                }
                if (empty($updates)) erro('Nenhum campo para atualizar');

                if (array_key_exists('stock', $body)) {
                    $s = (int)$body['stock'];
                    $updates[] = 'estado = ?';
                    $params[]  = $s === 0 ? 'esgotado' : ($s <= 10 ? 'stock_baixo' : 'disponivel');
                }

                $params[] = $id;
                $stmt = $db->prepare('UPDATE produtos SET ' . implode(', ', $updates) . ' WHERE id = ?');
                $stmt->execute($params);

                $novo = $db->prepare('SELECT * FROM produtos WHERE id = ?');
                $novo->execute([$id]);
                resposta($novo->fetch());
            }

            if ($method === 'DELETE' && $id) {
                $stmt = $db->prepare('DELETE FROM produtos WHERE id = ?');
                $stmt->execute([$id]);
                if ($stmt->rowCount() === 0) erro('Produto não encontrado', 404);
                resposta(['mensagem' => 'Produto eliminado']);
            }

            erro('Método não suportado', 405);

        // ══════════════════════════════════════════════
        //  PARCEIROS
        // ══════════════════════════════════════════════
        case 'parceiros':
            if ($method === 'GET') {
                if ($id) {
                    $stmt = $db->prepare('SELECT * FROM parceiros WHERE id = ?');
                    $stmt->execute([$id]);
                    $p = $stmt->fetch();
                    if (!$p) erro('Parceiro não encontrado', 404);
                    resposta($p);
                }
                $stmt = $db->query('SELECT * FROM parceiros WHERE ativo = 1 ORDER BY nome');
                resposta($stmt->fetchAll());
            }

            if ($method === 'POST') {
                if (empty($body['nome'])) erro('Campo obrigatório em falta: nome');
                $stmt = $db->prepare('
                    INSERT INTO parceiros (nome, localizacao, manager, volume_anual, tipo)
                    VALUES (?, ?, ?, ?, ?)
                ');
                $stmt->execute([
                    $body['nome'],
                    $body['localizacao'] ?? null,
                    $body['manager']     ?? null,
                    (float)($body['volume_anual'] ?? 0),
                    $body['tipo']        ?? 'normal',
                ]);
                $novo = $db->prepare('SELECT * FROM parceiros WHERE id = ?');
                $novo->execute([$db->lastInsertId()]);
                resposta($novo->fetch(), 201);
            }

            if ($method === 'PUT' && $id) {
                $updates = [];
                $params  = [];
                $permitidos = ['nome','localizacao','manager','volume_anual','tipo','ativo'];
                foreach ($permitidos as $campo) {
                    if (array_key_exists($campo, $body)) {
                        $updates[] = "$campo = ?";
                        $params[]  = $body[$campo];
                    }
                }
                if (empty($updates)) erro('Nenhum campo para atualizar');
                $params[] = $id;
                $stmt = $db->prepare('UPDATE parceiros SET ' . implode(', ', $updates) . ' WHERE id = ?');
                $stmt->execute($params);
                $novo = $db->prepare('SELECT * FROM parceiros WHERE id = ?');
                $novo->execute([$id]);
                resposta($novo->fetch());
            }

            if ($method === 'DELETE' && $id) {
                $stmt = $db->prepare('UPDATE parceiros SET ativo = 0 WHERE id = ?');
                $stmt->execute([$id]);
                resposta(['mensagem' => 'Parceiro desativado']);
            }

            erro('Método não suportado', 405);

        // ══════════════════════════════════════════════
        //  PEDIDOS
        // ══════════════════════════════════════════════
        case 'pedidos':
            if ($method === 'GET') {
                if ($id) {
                    $stmt = $db->prepare('SELECT * FROM v_pedidos_completos WHERE id = ?');
                    $stmt->execute([$id]);
                    $p = $stmt->fetch();
                    if (!$p) erro('Pedido não encontrado', 404);

                    $itens = $db->prepare('
                        SELECT pi.*, pr.nome AS produto_nome, pr.sku
                        FROM pedido_itens pi
                        JOIN produtos pr ON pr.id = pi.produto_id
                        WHERE pi.pedido_id = ?
                    ');
                    $itens->execute([$id]);
                    $p['itens'] = $itens->fetchAll();
                    resposta($p);
                }

                $where  = '';
                $params = [];
                if (!empty($_GET['estado'])) {
                    $where    = 'WHERE estado = ?';
                    $params[] = $_GET['estado'];
                }

                $stmt = $db->prepare("SELECT * FROM v_pedidos_completos $where");
                $stmt->execute($params);
                resposta($stmt->fetchAll());
            }

            if ($method === 'POST') {
                if (empty($body['parceiro_id'])) erro('Campo obrigatório em falta: parceiro_id');
                if (empty($body['itens']) || !is_array($body['itens'])) erro('É necessário incluir pelo menos um item');

                $db->beginTransaction();

                $total = 0.0;
                $linhas = [];
                foreach ($body['itens'] as $item) {
                    if (empty($item['produto_id']) || empty($item['quantidade'])) {
                        $db->rollBack();
                        erro('Cada item precisa de produto_id e quantidade');
                    }
                    $prod = $db->prepare('SELECT * FROM produtos WHERE id = ? FOR UPDATE');
                    $prod->execute([$item['produto_id']]);
                    $produto = $prod->fetch();
                    if (!$produto) { $db->rollBack(); erro('Produto ' . $item['produto_id'] . ' não encontrado', 404); }
                    $qty = (int)$item['quantidade'];
                    if ($produto['stock'] < $qty) {
                        $db->rollBack();
                        erro('Stock insuficiente para "' . $produto['nome'] . '" (disponível: ' . $produto['stock'] . ')', 409);
                    }
                    $total   += $produto['preco'] * $qty;
                    $linhas[] = ['produto_id' => $produto['id'], 'quantidade' => $qty, 'preco' => $produto['preco']];
                }

                $ins = $db->prepare('
                    INSERT INTO pedidos (parceiro_id, referencia_externa, total, estado)
                    VALUES (?, ?, ?, \'pendente\')
                ');
                $ins->execute([$body['parceiro_id'], $body['referencia_externa'] ?? null, round($total, 2)]);
                $pedidoId = (int)$db->lastInsertId();

                foreach ($linhas as $linha) {
                    $db->prepare('INSERT INTO pedido_itens (pedido_id, produto_id, quantidade, preco_unitario) VALUES (?,?,?,?)')
                       ->execute([$pedidoId, $linha['produto_id'], $linha['quantidade'], $linha['preco']]);

                    $db->prepare('UPDATE produtos SET stock = stock - ? WHERE id = ?')
                       ->execute([$linha['quantidade'], $linha['produto_id']]);
                }

                $db->commit();

                $novo = $db->prepare('SELECT * FROM v_pedidos_completos WHERE id = ?');
                $novo->execute([$pedidoId]);
                resposta($novo->fetch(), 201);
            }

            if ($method === 'PUT' && $id) {
                $permitidos = ['estado', 'referencia_externa'];
                $updates = [];
                $params  = [];
                foreach ($permitidos as $campo) {
                    if (array_key_exists($campo, $body)) {
                        $updates[] = "$campo = ?";
                        $params[]  = $body[$campo];
                    }
                }
                if (empty($updates)) erro('Nenhum campo para atualizar');
                $params[] = $id;
                $db->prepare('UPDATE pedidos SET ' . implode(', ', $updates) . ' WHERE id = ?')->execute($params);
                $novo = $db->prepare('SELECT * FROM v_pedidos_completos WHERE id = ?');
                $novo->execute([$id]);
                resposta($novo->fetch());
            }

            erro('Método não suportado', 405);

        // ══════════════════════════════════════════════
        //  DASHBOARD – estatísticas rápidas
        // ══════════════════════════════════════════════
        case 'dashboard':
            if ($method !== 'GET') erro('Método não suportado', 405);

            $stock = $db->query('
                SELECT
                  COUNT(*)                                                   AS total_skus,
                  SUM(stock)                                                 AS total_unidades,
                  SUM(stock * preco)                                         AS valor_total_stock,
                  SUM(CASE WHEN estado = "esgotado"    THEN 1 ELSE 0 END)   AS esgotados,
                  SUM(CASE WHEN estado = "stock_baixo" THEN 1 ELSE 0 END)   AS stock_baixo
                FROM produtos
            ')->fetch();

            $vendas = $db->query('
                SELECT
                  COUNT(*)  AS total_pedidos,
                  SUM(total) AS receita_total
                FROM pedidos
            ')->fetch();

            $recentes = $db->query('
                SELECT * FROM v_pedidos_completos LIMIT 5
            ')->fetchAll();

            $marcas = $db->query('SELECT * FROM v_stock_por_marca')->fetchAll();

            resposta([
                'stock'    => $stock,
                'vendas'   => $vendas,
                'recentes' => $recentes,
                'por_marca'=> $marcas,
            ]);

        // ══════════════════════════════════════════════
        //  HEALTH CHECK
        // ══════════════════════════════════════════════
        case 'health':
            $db->query('SELECT 1');
            resposta(['status' => 'ok', 'service' => 'footwear-atelier-api']);

        default:
            erro('Endpoint não encontrado. Usa: stock, parceiros, pedidos, dashboard, health', 404);
    }

} catch (PDOException $e) {
    erro('Erro de base de dados: ' . $e->getMessage(), 500);
} catch (Throwable $e) {
    erro('Erro interno: ' . $e->getMessage(), 500);
}
