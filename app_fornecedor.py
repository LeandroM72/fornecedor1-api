from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import mysql.connector
from datetime import datetime
import json
import os
import time
import threading
import socketio as sio_client
import urllib.error
import urllib.request
from urllib.parse import urlparse
from collections import defaultdict

app = Flask(__name__)
app.config['SECRET_KEY'] = 'footwear_atelier_secret_2024'
CORS(app, origins="*", allow_headers=["Content-Type", "Authorization", "X-API-Key", "ngrok-skip-browser-warning"])

@app.after_request
def after_request(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-API-Key, ngrok-skip-browser-warning"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    return response

@app.errorhandler(Exception)
def handle_unexpected_error(error):
    return jsonify({'erro': str(error)}), 500

socketio = SocketIO(app, cors_allowed_origins="*")

# ── CONFIGURAÇÃO DA BASE DE DADOS ──
def env_first(*names, default=None):
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return default

def build_db_config():
    mysql_url = env_first('MYSQL_URL', 'DATABASE_URL')
    if mysql_url:
        parsed = urlparse(mysql_url)
        return {
            'host': parsed.hostname,
            'port': parsed.port or 3306,
            'user': parsed.username,
            'password': parsed.password,
            'database': parsed.path.lstrip('/'),
        }
    return {
        'host':     env_first('DB_HOST',     'MYSQLHOST',     default='localhost'),
        'port':     int(env_first('DB_PORT', 'MYSQLPORT',     default='3306')),
        'user':     env_first('DB_USER',     'MYSQLUSER',     default='root'),
        'password': env_first('DB_PASSWORD', 'MYSQLPASSWORD', default=''),
        'database': env_first('DB_NAME',     'MYSQLDATABASE', default='footwear_atelier'),
    }

DB_CONFIG = build_db_config()
INTEGRATION_API_KEY = os.getenv('INTEGRATION_API_KEY', '').strip()
SCHEMA_READY = False

SAMPLE_PRODUCTS = [
    ('Air Jordan 1 Retro High',   'AJ1-863-WT',    'Nike',        42, 248, 189.99),
    ('Nike Air Max 270',          'NK-AM270-001',  'Nike',        42,   0, 149.99),
    ('New Balance 550',           'NB-550-NY',     'New Balance', 43,  12, 120.00),
    ('New Balance 550',           'NB-550-GRN',    'New Balance', 40,  12,  99.99),
    ('Nike Dunk Low',             'NK-DUNK-L-GR',  'Nike',        42,  86, 119.99),
    ('Nike Dunk Low Retro',       'NK-DL-RET',     'Nike',        44,  12, 109.99),
    ('Yeezy Boost 350 V2 Beluga', 'AD-YB-350-CB',  'Adidas',      42, 542, 299.99),
    ('Adidas NMD R1 V2',          'AD-NMD-V2-BK',  'Adidas',      42, 156,  89.99),
    ('Reebok Classic Leather',    'RBK-CLS-WT',    'Reebok',      42, 312,  69.99),
    ('Asics Gel-Kayano 30',       'AS-GK30-BL',    'Asics',       42,  90, 159.99),
    ('Puma Suede Classic',        'PU-SD-BK',      'Puma',        41,  55,  85.00),
    ('Puma Suede Classic',        'PM-SUE-CL-42',  'Puma',        42,  55,  74.99),
    ('Vans Old Skool',            'VN-OS-BK-42',   'Vans',        42, 178,  64.99),
    ('Adidas Ultraboost 22',      'AD-UB22-045',   'Adidas',      40, 120, 189.00),
    ('Adidas Forum Mid',          'AD-FM-WHT',     'Adidas',      41,  95, 120.00),
    ('Puma RS-X Efekt',           'PU-RSX-EF',     'Puma',        43,  60, 135.00),
]

SKU_RENAMES = {
    'NK-AM270-NY': 'NK-AM270-001',
}

SAMPLE_PARCEIROS = [
    ('CalcinhaShop',  'Lisboa, Avenida da Liberdade', 'Ana Martins',  245000.00, 'premium'),
    ('Urban Sole',    'Porto, Rua de Santa Catarina', 'João Santos',  182500.00, 'normal'),
    ('Classic Kicks', 'Braga, Centro Histórico',      'Marto Costa',   94200.00, 'normal'),
    ('Elite Sneakers','Algarve, Vilamoura Marina',    'Rui Pedro',    310000.00, 'premium'),
    ('EcoFootwear',   'Coimbra, Baixa',               'Luís Ferreira', 68000.00, 'normal'),
]


def ensure_database_schema(db):
    global SCHEMA_READY
    if SCHEMA_READY:
        return

    cursor = db.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS produtos (
                id            INT AUTO_INCREMENT PRIMARY KEY,
                nome          VARCHAR(150)   NOT NULL,
                sku           VARCHAR(50)    NOT NULL UNIQUE,
                marca         VARCHAR(80),
                tamanho       INT,
                stock         INT            NOT NULL DEFAULT 0,
                preco         DECIMAL(10,2)  NOT NULL,
                estado        ENUM('disponivel','stock_baixo','esgotado')
                                GENERATED ALWAYS AS (
                                    CASE
                                        WHEN stock = 0     THEN 'esgotado'
                                        WHEN stock <= 10   THEN 'stock_baixo'
                                        ELSE 'disponivel'
                                    END
                                ) STORED
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS parceiros (
                id            INT AUTO_INCREMENT PRIMARY KEY,
                nome          VARCHAR(100)   NOT NULL,
                localizacao   VARCHAR(200),
                manager       VARCHAR(100),
                volume_anual  DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
                tipo          ENUM('normal','premium') NOT NULL DEFAULT 'normal',
                ativo         TINYINT(1)     NOT NULL DEFAULT 1,
                criado_em     DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pedidos (
                id                  INT AUTO_INCREMENT PRIMARY KEY,
                parceiro_id         INT,
                referencia_externa  VARCHAR(120) UNIQUE,
                total               DECIMAL(10,2) NOT NULL DEFAULT 0.00,
                estado              ENUM('pendente','em_processamento','enviado','cancelado')
                                        NOT NULL DEFAULT 'pendente',
                criado_em           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (parceiro_id) REFERENCES parceiros(id) ON DELETE SET NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pedido_itens (
                id              INT AUTO_INCREMENT PRIMARY KEY,
                pedido_id       INT           NOT NULL,
                produto_id      INT           NOT NULL,
                quantidade      INT           NOT NULL DEFAULT 1,
                preco_unitario  DECIMAL(10,2) NOT NULL DEFAULT 0.00,
                FOREIGN KEY (pedido_id)  REFERENCES pedidos(id)  ON DELETE CASCADE,
                FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("SELECT COUNT(*) FROM produtos")
        if cursor.fetchone()[0] == 0:
            cursor.executemany(
                "INSERT INTO produtos (nome, sku, marca, tamanho, stock, preco) VALUES (%s,%s,%s,%s,%s,%s)",
                SAMPLE_PRODUCTS
            )
        else:
            for sku_antigo, sku_novo in SKU_RENAMES.items():
                cursor.execute("SELECT id FROM produtos WHERE sku = %s", (sku_novo,))
                if cursor.fetchone() is None:
                    cursor.execute("UPDATE produtos SET sku = %s WHERE sku = %s", (sku_novo, sku_antigo))

            for produto in SAMPLE_PRODUCTS:
                cursor.execute("SELECT id FROM produtos WHERE sku = %s", (produto[1],))
                if cursor.fetchone() is None:
                    cursor.execute(
                        "INSERT INTO produtos (nome, sku, marca, tamanho, stock, preco) VALUES (%s,%s,%s,%s,%s,%s)",
                        produto
                    )

        cursor.execute("SELECT COUNT(*) FROM parceiros")
        if cursor.fetchone()[0] == 0:
            cursor.executemany(
                "INSERT INTO parceiros (nome, localizacao, manager, volume_anual, tipo) VALUES (%s,%s,%s,%s,%s)",
                SAMPLE_PARCEIROS
            )

        db.commit()
        SCHEMA_READY = True
    except Exception:
        db.rollback()
        raise
    finally:
        cursor.close()


def get_db():
    db = mysql.connector.connect(**DB_CONFIG)
    ensure_database_schema(db)
    return db


# ══════════════════════════════════════
#  HEALTH
# ══════════════════════════════════════

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'service': 'footwear-atelier-api'})


# ══════════════════════════════════════
#  STOCK
# ══════════════════════════════════════

@app.route('/api/stock', methods=['GET'])
def get_stock():
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        filtros = []
        params  = []
        if request.args.get('marca'):
            filtros.append("marca = %s")
            params.append(request.args['marca'])
        if request.args.get('estado'):
            filtros.append("estado = %s")
            params.append(request.args['estado'])
        where = ("WHERE " + " AND ".join(filtros)) if filtros else ""
        cursor.execute(f"SELECT * FROM produtos {where} ORDER BY nome, tamanho", params)
        produtos = cursor.fetchall()
        cursor.close(); db.close()
        return jsonify(produtos)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/stock/<int:produto_id>', methods=['GET'])
def get_produto(produto_id):
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM produtos WHERE id = %s", (produto_id,))
        produto = cursor.fetchone()
        cursor.close(); db.close()
        if not produto:
            return jsonify({'erro': 'Produto não encontrado'}), 404
        return jsonify(produto)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/stock', methods=['POST'])
def criar_produto():
    data = request.get_json()
    obrigatorios = ['nome', 'sku', 'preco']
    for campo in obrigatorios:
        if not data or campo not in data:
            return jsonify({'erro': f'Campo obrigatório em falta: {campo}'}), 400
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "INSERT INTO produtos (nome, sku, marca, tamanho, stock, preco) VALUES (%s,%s,%s,%s,%s,%s)",
            (data['nome'], data['sku'], data.get('marca'), data.get('tamanho'),
             int(data.get('stock', 0)), float(data['preco']))
        )
        db.commit()
        cursor.execute("SELECT * FROM produtos WHERE id = %s", (cursor.lastrowid,))
        novo = cursor.fetchone()
        cursor.close(); db.close()
        return jsonify(novo), 201
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/stock/<int:produto_id>', methods=['PUT'])
def atualizar_produto(produto_id):
    data = request.get_json()
    permitidos = ['nome', 'sku', 'marca', 'tamanho', 'stock', 'preco']
    updates = {k: data[k] for k in permitidos if k in data}
    if not updates:
        return jsonify({'erro': 'Nenhum campo para atualizar'}), 400
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        set_clause = ", ".join(f"{k} = %s" for k in updates)
        cursor.execute(
            f"UPDATE produtos SET {set_clause} WHERE id = %s",
            list(updates.values()) + [produto_id]
        )
        db.commit()

        stock_novo = updates.get('stock')
        if stock_novo is not None and int(stock_novo) <= 10:
            cursor.execute("SELECT nome FROM produtos WHERE id = %s", (produto_id,))
            prod = cursor.fetchone()
            socketio.emit('alerta_stock', {
                'produto_id': produto_id,
                'nome': prod['nome'] if prod else '',
                'stock_restante': int(stock_novo),
                'urgente': int(stock_novo) <= 2
            })

        cursor.execute("SELECT * FROM produtos WHERE id = %s", (produto_id,))
        atualizado = cursor.fetchone()
        cursor.close(); db.close()
        if not atualizado:
            return jsonify({'erro': 'Produto não encontrado'}), 404
        return jsonify(atualizado)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/stock/<int:produto_id>', methods=['DELETE'])
def eliminar_produto(produto_id):
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("DELETE FROM produtos WHERE id = %s", (produto_id,))
        db.commit()
        afetados = cursor.rowcount
        cursor.close(); db.close()
        if afetados == 0:
            return jsonify({'erro': 'Produto não encontrado'}), 404
        return jsonify({'mensagem': 'Produto eliminado'})
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


# ══════════════════════════════════════
#  PARCEIROS
# ══════════════════════════════════════

@app.route('/api/parceiros', methods=['GET'])
def get_parceiros():
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM parceiros WHERE ativo = 1 ORDER BY nome")
        parceiros = cursor.fetchall()
        cursor.close(); db.close()
        return jsonify(parceiros)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/parceiros/<int:parceiro_id>', methods=['GET'])
def get_parceiro(parceiro_id):
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM parceiros WHERE id = %s", (parceiro_id,))
        p = cursor.fetchone()
        cursor.close(); db.close()
        if not p:
            return jsonify({'erro': 'Parceiro não encontrado'}), 404
        return jsonify(p)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/parceiros', methods=['POST'])
def criar_parceiro():
    data = request.get_json()
    if not data or not data.get('nome'):
        return jsonify({'erro': 'Campo obrigatório em falta: nome'}), 400
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "INSERT INTO parceiros (nome, localizacao, manager, volume_anual, tipo) VALUES (%s,%s,%s,%s,%s)",
            (data['nome'], data.get('localizacao'), data.get('manager'),
             float(data.get('volume_anual', 0)), data.get('tipo', 'normal'))
        )
        db.commit()
        cursor.execute("SELECT * FROM parceiros WHERE id = %s", (cursor.lastrowid,))
        novo = cursor.fetchone()
        cursor.close(); db.close()
        return jsonify(novo), 201
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


# ══════════════════════════════════════
#  PEDIDOS (encomendas das lojas)
# ══════════════════════════════════════

@app.route('/api/pedidos', methods=['GET'])
def get_pedidos():
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        filtro_estado = request.args.get('estado')
        where  = "WHERE p.estado = %s" if filtro_estado else ""
        params = [filtro_estado] if filtro_estado else []
        cursor.execute(f"""
            SELECT p.*, par.nome AS parceiro_nome, par.localizacao AS parceiro_local,
                   par.manager, COUNT(pi.id) AS total_itens
            FROM pedidos p
            LEFT JOIN parceiros par ON par.id = p.parceiro_id
            LEFT JOIN pedido_itens pi ON pi.pedido_id = p.id
            {where}
            GROUP BY p.id, par.nome, par.localizacao, par.manager
            ORDER BY p.criado_em DESC
            LIMIT 100
        """, params)
        pedidos = cursor.fetchall()
        cursor.close(); db.close()
        return jsonify(pedidos)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/pedidos/<int:pedido_id>', methods=['GET'])
def get_pedido(pedido_id):
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("""
            SELECT p.*, par.nome AS parceiro_nome
            FROM pedidos p
            LEFT JOIN parceiros par ON par.id = p.parceiro_id
            WHERE p.id = %s
        """, (pedido_id,))
        pedido = cursor.fetchone()
        if not pedido:
            cursor.close(); db.close()
            return jsonify({'erro': 'Pedido não encontrado'}), 404
        cursor.execute("""
            SELECT pi.*, pr.nome AS produto_nome, pr.sku
            FROM pedido_itens pi
            JOIN produtos pr ON pr.id = pi.produto_id
            WHERE pi.pedido_id = %s
        """, (pedido_id,))
        pedido['itens'] = cursor.fetchall()
        cursor.close(); db.close()
        return jsonify(pedido)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/pedidos', methods=['POST'])
def criar_pedido():
    """
    Endpoint chamado quando uma loja encomenda stock ao fornecedor.

    Body JSON esperado:
    {
        "parceiro_id": 1,
        "referencia_externa": "CS-REQ-001",
        "itens": [
            {"sku": "AD-FM-WHT", "quantidade": 20},
            {"produto_id": 4, "sku": "NB-550-GRN", "quantidade": 10}
        ]
    }
    """
    if INTEGRATION_API_KEY:
        received_key = request.headers.get('X-API-Key', '').strip()
        if received_key != INTEGRATION_API_KEY:
            return jsonify({'erro': 'Não autorizado'}), 401

    data = request.get_json()
    ref_externa = (request.headers.get('X-Idempotency-Key', '') or
                   str(data.get('referencia_externa', ''))).strip() if data else ''

    if not data or not data.get('parceiro_id') or not data.get('itens'):
        return jsonify({'erro': 'Campos obrigatórios: parceiro_id, itens'}), 400

    fornecedor_key_pedido = str((data or {}).get('fornecedor_key') or '').strip()
    if fornecedor_key_pedido and fornecedor_key_pedido != FORNECEDOR_KEY:
        return jsonify({
            'erro': f'Pedido pertence a {fornecedor_key_pedido}, este backend aceita apenas {FORNECEDOR_KEY}'
        }), 403

    db = get_db()
    cursor = db.cursor(dictionary=True)

    for item in data['itens']:
        sku = str(item.get('sku') or '').strip()
        if not sku:
            continue

        cursor.execute("SELECT id FROM produtos WHERE sku = %s", (sku,))
        produto = cursor.fetchone()
        if not produto and sku in MAPEAMENTO_SKUS:
            cursor.execute("SELECT id FROM produtos WHERE sku = %s", (MAPEAMENTO_SKUS[sku],))
            produto = cursor.fetchone()

        if not produto:
            return jsonify({'erro': f'Produto SKU {sku} não existe no fornecedor'}), 404

        item['produto_id'] = produto['id']

    itens_por_produto = defaultdict(int)
    for item in data['itens']:
        pid = item.get('produto_id')
        qty = item.get('quantidade')
        if not isinstance(pid, int) or not isinstance(qty, int) or qty <= 0:
            return jsonify({'erro': 'Item inválido. Use sku ou produto_id, e quantidade (int > 0)'}), 400
        itens_por_produto[pid] += qty

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        if ref_externa:
            cursor.execute("SELECT id FROM pedidos WHERE referencia_externa = %s", (ref_externa,))
            existente = cursor.fetchone()
            if existente:
                return jsonify({
                    'sucesso': True, 'pedido_id': existente['id'],
                    'duplicado': True, 'mensagem': 'Pedido já registado (idempotência).'
                }), 200

        total = 0.0
        itens_detalhes = []

        for pid, qty in itens_por_produto.items():
            cursor.execute("SELECT * FROM produtos WHERE id = %s", (pid,))
            produto = cursor.fetchone()
            if not produto:
                db.rollback()
                return jsonify({'erro': f'Produto ID {pid} não existe'}), 404
            preco = float(produto['preco'])
            total += preco * qty
            itens_detalhes.append({
                'produto_id': pid,
                'nome': produto['nome'],
                'preco_unitario': preco,
                'quantidade': qty,
                'subtotal': preco * qty,
                'stock_antes': produto['stock'],
                'stock_depois': produto['stock'],
            })

        cursor.execute(
            "INSERT INTO pedidos (parceiro_id, referencia_externa, total, estado, criado_em) VALUES (%s,%s,%s,'pendente',%s)",
            (data['parceiro_id'], ref_externa or None, round(total, 2), datetime.now())
        )
        pedido_id = cursor.lastrowid

        for item in itens_detalhes:
            cursor.execute(
                "INSERT INTO pedido_itens (pedido_id, produto_id, quantidade, preco_unitario) VALUES (%s,%s,%s,%s)",
                (pedido_id, item['produto_id'], item['quantidade'], item['preco_unitario'])
            )

        db.commit()

        notificacao = {
            'pedido_id': pedido_id,
            'parceiro_id': data['parceiro_id'],
            'total': total,
            'itens': itens_detalhes,
            'data_hora': datetime.now().strftime('%d/%m/%Y %H:%M:%S')
        }
        socketio.emit('novo_pedido', notificacao)

        return jsonify({
            'sucesso': True,
            'pedido_id': pedido_id,
            'total': total,
            'itens': itens_detalhes,
            'mensagem': f'Pedido #{pedido_id} registado como pendente. O stock so baixa ao enviar.'
        }), 201

    except Exception as e:
        db.rollback()
        return jsonify({'erro': str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/api/pedidos/<int:pedido_id>', methods=['PUT'])
def atualizar_pedido(pedido_id):
    data = request.get_json()
    permitidos = ['estado', 'referencia_externa']
    updates = {k: data[k] for k in permitidos if k in (data or {})}
    if not updates:
        return jsonify({'erro': 'Nenhum campo para atualizar'}), 400
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        set_clause = ", ".join(f"{k} = %s" for k in updates)
        cursor.execute(
            f"UPDATE pedidos SET {set_clause} WHERE id = %s",
            list(updates.values()) + [pedido_id]
        )
        db.commit()

        if updates.get('estado') == 'enviado':
            socketio.emit('pedido_enviado', {'pedido_id': pedido_id})

        cursor.execute("""
            SELECT p.*, par.nome AS parceiro_nome
            FROM pedidos p LEFT JOIN parceiros par ON par.id = p.parceiro_id
            WHERE p.id = %s
        """, (pedido_id,))
        atualizado = cursor.fetchone()
        cursor.close(); db.close()
        if not atualizado:
            return jsonify({'erro': 'Pedido não encontrado'}), 404
        return jsonify(atualizado)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


# ══════════════════════════════════════
#  DASHBOARD — estatísticas
# ══════════════════════════════════════

@app.route('/api/dashboard', methods=['GET'])
def dashboard():
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("""
            SELECT COUNT(*) AS total_skus, SUM(stock) AS total_unidades,
                   SUM(stock * preco) AS valor_total_stock,
                   SUM(CASE WHEN estado = 'esgotado'    THEN 1 ELSE 0 END) AS esgotados,
                   SUM(CASE WHEN estado = 'stock_baixo' THEN 1 ELSE 0 END) AS stock_baixo
            FROM produtos
        """)
        stock = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*) AS total_pedidos, SUM(total) AS receita_total
            FROM pedidos
        """)
        vendas = cursor.fetchone()

        cursor.execute("""
            SELECT p.*, par.nome AS parceiro_nome, COUNT(pi.id) AS total_itens
            FROM pedidos p
            LEFT JOIN parceiros par ON par.id = p.parceiro_id
            LEFT JOIN pedido_itens pi ON pi.pedido_id = p.id
            GROUP BY p.id, par.nome
            ORDER BY p.criado_em DESC
            LIMIT 5
        """)
        recentes = cursor.fetchall()

        cursor.execute("""
            SELECT marca, COUNT(*) AS total_skus, SUM(stock) AS total_unidades,
                   SUM(stock * preco) AS valor_total
            FROM produtos
            GROUP BY marca
            ORDER BY valor_total DESC
        """)
        por_marca = cursor.fetchall()

        cursor.close(); db.close()
        return jsonify({
            'stock':     stock,
            'vendas':    vendas,
            'recentes':  recentes,
            'por_marca': por_marca,
        })
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


# ══════════════════════════════════════
#  WEBSOCKET — eventos (servidor)
# ══════════════════════════════════════

@socketio.on('connect')
def on_connect():
    print(f'[WS] Cliente ligado: {request.sid}')
    emit('ligado', {'mensagem': 'Ligado ao Footwear Atelier em tempo real!'})

@socketio.on('disconnect')
def on_disconnect():
    print(f'[WS] Cliente desligado: {request.sid}')


# ══════════════════════════════════════
#  INTEGRAÇÃO — escuta alertas da loja
# ══════════════════════════════════════

LOJA_URL = os.getenv('LOJA_URL', 'https://trabalho-isi-production.up.railway.app').rstrip('/')
LOJA_API_KEY = os.getenv('LOJA_API_KEY', 'CalcinhaShop2026').strip()
FORNECEDOR_KEY = os.getenv('FORNECEDOR_KEY', 'fornecedor1').strip()
FORNECEDOR_NOME = os.getenv('FORNECEDOR_NOME', 'Fornecedor 1').strip()

# Mapeamento: nome do produto na loja → SKU do fornecedor
MAPEAMENTO_PRODUTOS = {
    'Nike Air Max 270':    'NK-AM270-001',
    'New Balance 550':     'NB-550-GRN',
    'Puma Suede Classic':  'PU-SD-BK',
    'Nike Dunk Low Retro': 'NK-DL-RET',
    'Adidas Ultraboost 22':'AD-UB22-045',
    'Adidas Forum Mid':    'AD-FM-WHT',
    'Puma RS-X Efekt':     'PU-RSX-EF',
}

MAPEAMENTO_SKUS = {}

QUANTIDADE_RESTOCK = int(os.getenv('QUANTIDADE_RESTOCK', '20'))
ENABLE_AUTO_RESTOCK = os.getenv('ENABLE_AUTO_RESTOCK', 'false').lower() == 'true'


def loja_request(path, method='GET', body=None):
    data = None
    headers = {
        'Content-Type': 'application/json',
        'ngrok-skip-browser-warning': 'true',
    }
    if LOJA_API_KEY:
        headers['X-API-Key'] = LOJA_API_KEY
    if body is not None:
        data = json.dumps(body).encode('utf-8')

    req = urllib.request.Request(
        f'{LOJA_URL}{path}',
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read().decode('utf-8')
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', errors='replace')
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = {'erro': raw or e.reason}
        raise RuntimeError(json.dumps(detail, ensure_ascii=False))


def encontrar_produto_fornecedor(cursor, pedido_loja):
    fornecedor_produto_id = pedido_loja.get('fornecedor_produto_id')
    if fornecedor_produto_id:
        cursor.execute("SELECT * FROM produtos WHERE id = %s FOR UPDATE", (fornecedor_produto_id,))
        produto = cursor.fetchone()
        if produto:
            return produto

    sku_loja = pedido_loja.get('sku')
    skus_possiveis = []
    if sku_loja:
        skus_possiveis.append(sku_loja)
        if sku_loja in MAPEAMENTO_SKUS:
            skus_possiveis.append(MAPEAMENTO_SKUS[sku_loja])

    nome = pedido_loja.get('produto_nome')
    if nome and nome in MAPEAMENTO_PRODUTOS:
        skus_possiveis.append(MAPEAMENTO_PRODUTOS[nome])

    for sku in dict.fromkeys(skus_possiveis):
        cursor.execute("SELECT * FROM produtos WHERE sku = %s FOR UPDATE", (sku,))
        produto = cursor.fetchone()
        if produto:
            return produto

    return None


def sincronizar_produtos_dos_pedidos(pedidos):
    if not pedidos:
        return

    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        for pedido in pedidos:
            sku = (pedido.get('sku') or '').strip()
            nome = (pedido.get('produto_nome') or '').strip()
            if not sku or not nome:
                continue

            cursor.execute("SELECT id FROM produtos WHERE sku = %s", (sku,))
            if cursor.fetchone():
                continue

            preco = float(pedido.get('produto_preco') or 0)
            cursor.execute(
                "INSERT INTO produtos (nome, sku, marca, tamanho, stock, preco) VALUES (%s,%s,%s,%s,%s,%s)",
                (nome, sku, None, None, 0, preco)
            )

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        cursor.close()
        db.close()


def pedidos_do_fornecedor_atual(pedidos):
    if not FORNECEDOR_KEY:
        return pedidos or []
    return [
        pedido for pedido in (pedidos or [])
        if str(pedido.get('fornecedor_key') or '').strip() == FORNECEDOR_KEY
    ]


@app.route('/api/pedidos-fornecedor', methods=['GET'])
def get_pedidos_fornecedor_railway():
    try:
        pedidos = pedidos_do_fornecedor_atual(loja_request('/api/pedidos-fornecedor'))
        return jsonify(pedidos)
    except Exception as e:
        return jsonify({'erro': str(e)}), 502


def buscar_pedido_loja_do_fornecedor(pedido_id):
    pedidos = pedidos_do_fornecedor_atual(loja_request('/api/pedidos-fornecedor'))
    return next((p for p in pedidos if int(p.get('id', 0)) == pedido_id), None)


def payload_envio_loja(pedido_loja, produto, quantidade, stock_atual):
    sku = pedido_loja.get('sku') or produto.get('sku')
    return {
        'estado': 'enviado',
        'status': 'enviado',
        'fornecedor_key': FORNECEDOR_KEY,
        'fornecedor_nome': FORNECEDOR_NOME,
        'sku': sku,
        'quantidade': quantidade,
        'quantidade_enviada': quantidade,
        'stock_reposto': 1,
        'fornecedor_produto_id': produto['id'],
        'stock_fornecedor_atual': stock_atual,
    }


@app.route('/api/pedidos-fornecedor/<int:pedido_id>', methods=['PUT', 'PATCH'])
def atualizar_pedido_fornecedor_railway(pedido_id):
    data = request.get_json() or {}
    estado = data.get('estado')
    if not estado:
        return jsonify({'erro': 'Campo obrigatorio: estado'}), 400

    if estado == 'enviado':
        return enviar_stock_pedido_fornecedor_railway(pedido_id)

    try:
        pedido_loja = buscar_pedido_loja_do_fornecedor(pedido_id)
        if not pedido_loja:
            return jsonify({'erro': f'Pedido da loja nao encontrado para {FORNECEDOR_KEY}'}), 404
        atualizado = loja_request(
            f'/api/pedidos-fornecedor/{pedido_id}',
            method='PATCH',
            body={
                'estado': estado,
                'status': estado,
                'fornecedor_key': FORNECEDOR_KEY,
                'fornecedor_nome': FORNECEDOR_NOME,
            },
        )
        return jsonify(atualizado)
    except Exception as e:
        return jsonify({'erro': str(e)}), 502


@app.route('/api/pedidos-fornecedor/<int:pedido_id>/enviar-stock', methods=['POST'])
def enviar_stock_pedido_fornecedor_railway(pedido_id):
    try:
        pedido_loja = buscar_pedido_loja_do_fornecedor(pedido_id)
        if not pedido_loja:
            return jsonify({'erro': f'Pedido da loja nao encontrado para {FORNECEDOR_KEY}'}), 404

        quantidade = int(pedido_loja.get('quantidade') or 0)
        if quantidade <= 0:
            return jsonify({'erro': 'Pedido sem quantidade valida'}), 400

        referencia_local = f"LOJA-{FORNECEDOR_KEY}-{pedido_id}"
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            produto = encontrar_produto_fornecedor(cursor, pedido_loja)
            if not produto:
                db.rollback()
                return jsonify({'erro': f'Produto nao encontrado no fornecedor para SKU {pedido_loja.get("sku")}'}), 404

            cursor.execute("SELECT id FROM pedidos WHERE referencia_externa = %s", (referencia_local,))
            ja_enviado = cursor.fetchone()
            if ja_enviado:
                stock_atual = int(produto['stock'])
            else:
                if int(produto['stock']) < quantidade:
                    db.rollback()
                    return jsonify({
                        'erro': f'Stock insuficiente no fornecedor para "{produto["nome"]}"',
                        'stock_disponivel': int(produto['stock']),
                        'quantidade_pedida': quantidade,
                    }), 409

                stock_atual = int(produto['stock']) - quantidade
                cursor.execute(
                    "UPDATE produtos SET stock = stock - %s WHERE id = %s",
                    (quantidade, produto['id'])
                )
                cursor.execute(
                    "INSERT INTO pedidos (parceiro_id, referencia_externa, total, estado, criado_em) VALUES (%s,%s,%s,'enviado',%s)",
                    (1, referencia_local, round(float(produto['preco']) * quantidade, 2), datetime.now())
                )
                pedido_local_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO pedido_itens (pedido_id, produto_id, quantidade, preco_unitario) VALUES (%s,%s,%s,%s)",
                    (pedido_local_id, produto['id'], quantidade, float(produto['preco']))
                )
                db.commit()

            payload = payload_envio_loja(pedido_loja, produto, quantidade, stock_atual)
            atualizado_loja = loja_request(
                f'/api/pedidos-fornecedor/{pedido_id}',
                method='PATCH',
                body=payload,
            )

            socketio.emit('pedido_enviado', {
                'pedido_id': pedido_id,
                'produto_id': produto['id'],
                'stock_fornecedor': stock_atual,
            })
            return jsonify({
                'sucesso': True,
                'pedido_id': pedido_id,
                'pedido_ja_descontado': bool(ja_enviado),
                'payload_loja': payload,
                'loja': atualizado_loja,
            })
        except Exception:
            db.rollback()
            raise
        finally:
            cursor.close()
            db.close()
    except Exception as e:
        return jsonify({'erro': str(e)}), 502


def criar_restock_automatico(nome_produto, sku_fornecedor, stock_restante):
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM produtos WHERE sku = %s", (sku_fornecedor,))
        produto = cursor.fetchone()
        if not produto:
            print(f"[RESTOCK] Produto não encontrado no fornecedor: {sku_fornecedor}")
            cursor.close(); db.close()
            return

        if produto['stock'] < QUANTIDADE_RESTOCK:
            print(f"[RESTOCK] Stock do fornecedor também insuficiente para {nome_produto} ({produto['stock']} unidades)")
            cursor.close(); db.close()
            return

        cursor.execute("SELECT id FROM parceiros WHERE nome LIKE '%CalcinhaShop%' LIMIT 1")
        parceiro = cursor.fetchone()
        parceiro_id = parceiro['id'] if parceiro else None

        ref = f"AUTO-{sku_fornecedor}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        total = float(produto['preco']) * QUANTIDADE_RESTOCK

        cursor.execute(
            "INSERT INTO pedidos (parceiro_id, referencia_externa, total, estado, criado_em) VALUES (%s,%s,%s,'pendente',%s)",
            (parceiro_id, ref, round(total, 2), datetime.now())
        )
        pedido_id = cursor.lastrowid

        cursor.execute(
            "INSERT INTO pedido_itens (pedido_id, produto_id, quantidade, preco_unitario) VALUES (%s,%s,%s,%s)",
            (pedido_id, produto['id'], QUANTIDADE_RESTOCK, float(produto['preco']))
        )

        cursor.execute(
            "UPDATE produtos SET stock = stock - %s WHERE id = %s",
            (QUANTIDADE_RESTOCK, produto['id'])
        )

        db.commit()
        cursor.close(); db.close()

        print(f"[RESTOCK] ✓ Pedido #{pedido_id} criado automaticamente — {QUANTIDADE_RESTOCK}x {nome_produto}")

        socketio.emit('novo_pedido', {
            'pedido_id':    pedido_id,
            'auto':         True,
            'produto_nome': nome_produto,
            'quantidade':   QUANTIDADE_RESTOCK,
            'total':        round(total, 2),
            'data_hora':    datetime.now().strftime('%d/%m/%Y %H:%M:%S'),
        })

    except Exception as e:
        print(f"[RESTOCK] Erro ao criar pedido automático: {e}")


def ligar_a_loja():
    cliente = sio_client.Client(reconnection=False, logger=False, engineio_logger=False)

    @cliente.on('connect')
    def on_connect():
        print(f'[LOJA-WS] Ligado à loja: {LOJA_URL}')

    @cliente.on('disconnect')
    def on_disconnect():
        print('[LOJA-WS] Desligado da loja.')

    @cliente.on('alerta_stock')
    def on_alerta_stock(data):
        nome        = data.get('nome', '')
        stock_resta = data.get('stock_restante', 0)
        print(f'[LOJA-WS] Alerta de stock: {nome} → {stock_resta} unidades restantes')

        sku = MAPEAMENTO_PRODUTOS.get(nome)
        if sku and ENABLE_AUTO_RESTOCK:
            criar_restock_automatico(nome, sku, stock_resta)
        elif sku:
            print(f'[LOJA-WS] Restock automatico desligado. Aguarda pedido da loja para {nome}.')
        else:
            print(f'[LOJA-WS] Produto sem mapeamento, ignorado: {nome}')

    @cliente.on('nova_compra')
    def on_nova_compra(data):
        print(f'[LOJA-WS] Nova compra na loja — total: {data.get("total", "?")} €')
        socketio.emit('nova_compra_loja', data)

    while True:
        try:
            if cliente.connected:
                cliente.disconnect()
            print(f'[LOJA-WS] A ligar a {LOJA_URL}...')
            cliente.connect(
                LOJA_URL,
                transports=['polling', 'websocket'],
                wait_timeout=15,
                headers={'ngrok-skip-browser-warning': 'true'},
            )
            cliente.wait()
        except Exception as e:
            print(f'[LOJA-WS] Erro de ligação: {e}. Nova tentativa em 10s...')
            try:
                cliente.disconnect()
            except Exception:
                pass
            time.sleep(10)


def arrancar_cliente_loja():
    t = threading.Thread(target=ligar_a_loja, daemon=True)
    t.start()


# ══════════════════════════════════════
#  ARRANQUE
# ══════════════════════════════════════

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5001'))
    debug_mode = os.getenv('FLASK_DEBUG', 'false').lower() == 'true'
    print("=" * 50)
    print("  Footwear Atelier API a arrancar...")
    print(f"  http://localhost:{port}")
    print(f"  A ligar à loja: {LOJA_URL}")
    print("=" * 50)
    arrancar_cliente_loja()
    socketio.run(app, host='0.0.0.0', port=port, debug=debug_mode, allow_unsafe_werkzeug=True)
