-- ══════════════════════════════════════════════════════════
--  FOOTWEAR ATELIER – Base de Dados do Fornecedor
--  Importar via phpMyAdmin ou: mysql -u root -p < database.sql
-- ══════════════════════════════════════════════════════════

CREATE DATABASE IF NOT EXISTS footwear_atelier
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE footwear_atelier;

-- ──────────────────────────────────────────────────────────
--  TABELA: produtos (inventário de sapatilhas)
-- ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS produtos (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  nome          VARCHAR(100)    NOT NULL,
  sku           VARCHAR(50)     NOT NULL UNIQUE,
  marca         VARCHAR(50),
  tamanho       VARCHAR(10),
  stock         INT             NOT NULL DEFAULT 0,
  preco         DECIMAL(10,2)   NOT NULL DEFAULT 0.00,
  estado        ENUM('disponivel','stock_baixo','esgotado') NOT NULL DEFAULT 'disponivel',
  criado_em     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  atualizado_em DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ──────────────────────────────────────────────────────────
--  TABELA: parceiros (lojas clientes)
-- ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS parceiros (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  nome          VARCHAR(100)    NOT NULL,
  localizacao   VARCHAR(200),
  manager       VARCHAR(100),
  volume_anual  DECIMAL(12,2)   NOT NULL DEFAULT 0.00,
  tipo          ENUM('normal','premium') NOT NULL DEFAULT 'normal',
  ativo         TINYINT(1)      NOT NULL DEFAULT 1,
  criado_em     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ──────────────────────────────────────────────────────────
--  TABELA: pedidos (encomendas das lojas)
-- ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS pedidos (
  id                  INT AUTO_INCREMENT PRIMARY KEY,
  parceiro_id         INT,
  referencia_externa  VARCHAR(100),
  total               DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
  estado              ENUM('pendente','em_processamento','enviado','cancelado') NOT NULL DEFAULT 'pendente',
  criado_em           DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (parceiro_id) REFERENCES parceiros(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- ──────────────────────────────────────────────────────────
--  TABELA: pedido_itens (linhas de cada pedido)
-- ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS pedido_itens (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  pedido_id       INT            NOT NULL,
  produto_id      INT            NOT NULL,
  quantidade      INT            NOT NULL DEFAULT 1,
  preco_unitario  DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
  FOREIGN KEY (pedido_id)  REFERENCES pedidos(id)  ON DELETE CASCADE,
  FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ══════════════════════════════════════════════════════════
--  DADOS DE EXEMPLO
-- ══════════════════════════════════════════════════════════

-- ── Produtos ──────────────────────────────────────────────
INSERT INTO produtos (nome, sku, marca, tamanho, stock, preco, estado) VALUES
('Air Jordan 1 Retro High',    'AJ1-863-WT',    'Nike',        '42',  248,  189.99, 'disponivel'),
('Air Jordan 1 Retro High',    'AJ1-863-WT-43', 'Nike',        '43',   85,  189.99, 'disponivel'),
('Air Jordan 1 Retro High',    'AJ1-863-WT-41', 'Nike',        '41',   12,  189.99, 'stock_baixo'),
('Nike Air Max 270',           'NK-AM270-001',  'Nike',        '42',    0,  149.99, 'esgotado'),
('New Balance 550',            'NB-550-NY',     'New Balance', '43',   12,  120.00, 'stock_baixo'),
('New Balance 550',            'NB-550-GRN',    'New Balance', '40',   12,   99.99, 'stock_baixo'),
('New Balance 550',            'NB-550-GRN-42', 'New Balance', '42',  120,   99.99, 'disponivel'),
('Nike Dunk Low',              'NK-DUNK-L-GR',  'Nike',        '42',   86,  119.99, 'disponivel'),
('Nike Dunk Low Retro',        'NK-DL-RET',     'Nike',        '44',   12,  109.99, 'disponivel'),
('Yeezy Boost 350 V2 Beluga',  'AD-YB-350-CB',  'Adidas',     '42',  542,  299.99, 'disponivel'),
('Yeezy Boost 350 V2 Beluga',  'AD-YB-350-CB-43','Adidas',    '43',  198,  299.99, 'disponivel'),
('Adidas NMD R1 V2',           'AD-NMD-V2-BK',  'Adidas',     '42',  156,   89.99, 'disponivel'),
('Adidas NMD R1 V2',           'AD-NMD-V2-BK-41','Adidas',    '41',    4,   89.99, 'stock_baixo'),
('Reebok Classic Leather',     'RBK-CLS-WT',    'Reebok',     '42',  312,   69.99, 'disponivel'),
('Reebok Classic Leather',     'RBK-CLS-WT-43', 'Reebok',     '43',   77,   69.99, 'disponivel'),
('Asics Gel-Kayano 30',        'AS-GK30-BL',    'Asics',      '42',   90,  159.99, 'disponivel'),
('Puma Suede Classic',         'PU-SD-BK',      'Puma',       '41',   55,   85.00, 'disponivel'),
('Puma Suede Classic',         'PM-SUE-CL-42',  'Puma',       '42',   55,   74.99, 'disponivel'),
('Converse Chuck Taylor 70',   'CV-CT70-WH',    'Converse',   '42',  203,   84.99, 'disponivel'),
('Vans Old Skool',             'VN-OS-BK-42',   'Vans',       '42',  178,   64.99, 'disponivel'),
('Salomon XT-6',               'SL-XT6-GR-42',  'Salomon',   '42',   28,  199.99, 'disponivel'),
('Adidas Ultraboost 22',       'AD-UB22-045',   'Adidas',    '40',  120,  189.00, 'disponivel'),
('Adidas Forum Mid',           'AD-FM-WHT',     'Adidas',    '41',   95,  120.00, 'disponivel'),
('Puma RS-X Efekt',            'PU-RSX-EF',     'Puma',      '43',   60,  135.00, 'disponivel');

-- ── Parceiros ─────────────────────────────────────────────
INSERT INTO parceiros (nome, localizacao, manager, volume_anual, tipo) VALUES
('CalcinhaShop',   'Lisboa, Avenida da Liberdade',    'Ana Martins',    245000.00, 'premium'),
('Urban Sole',     'Porto, Rua de Santa Catarina',    'João Santos',    182500.00, 'normal'),
('Classic Kicks',  'Braga, Centro Histórico',         'Marto Costa',     94200.00, 'normal'),
('Elite Sneakers', 'Algarve, Vilamoura Marina',       'Rui Pedro',      310000.00, 'premium'),
('EcoFootwear',    'Coimbra, Baixa',                  'Luís Ferreira',   68000.00, 'normal');

-- ── Pedidos ───────────────────────────────────────────────
INSERT INTO pedidos (parceiro_id, referencia_externa, total, estado, criado_em) VALUES
(1, 'PEDIDO-CS-001', 4250.00, 'pendente',          '2024-10-22 09:15:00'),
(3, 'PEDIDO-CK-001', 1890.00, 'pendente',          '2024-10-21 14:30:00'),
(5, 'PEDIDO-EF-001',12400.00, 'enviado',           '2024-10-20 11:00:00'),
(2, 'PEDIDO-US-001', 8320.00, 'enviado',           '2024-10-19 16:45:00'),
(4, 'PEDIDO-ES-001', 3550.00, 'enviado',           '2024-10-18 08:20:00'),
(1, 'PEDIDO-CS-002', 5980.00, 'em_processamento',  '2024-10-17 10:00:00'),
(2, 'PEDIDO-US-002', 2250.00, 'em_processamento',  '2024-10-16 13:30:00');

-- ── Itens dos pedidos ─────────────────────────────────────
INSERT INTO pedido_itens (pedido_id, produto_id, quantidade, preco_unitario) VALUES
(1,  1, 10, 189.99),
(1,  8,  5, 119.99),
(2, 14, 15,  69.99),
(2,  6,  5,  99.99),
(3, 10, 20, 299.99),
(3, 12, 10,  89.99),
(4,  8, 30, 119.99),
(4, 18, 10,  84.99),
(5, 14, 25,  69.99),
(5, 16,  5, 159.99),
(6,  1, 15, 189.99),
(6, 11, 10, 299.99),
(7, 19, 20,  64.99),
(7,  7, 10,  99.99);

-- ══════════════════════════════════════════════════════════
--  TRIGGER: atualiza estado do produto quando o stock muda
-- ══════════════════════════════════════════════════════════
DELIMITER $$

CREATE TRIGGER atualiza_estado_produto
BEFORE UPDATE ON produtos
FOR EACH ROW
BEGIN
  IF NEW.stock = 0 THEN
    SET NEW.estado = 'esgotado';
  ELSEIF NEW.stock <= 10 THEN
    SET NEW.estado = 'stock_baixo';
  ELSE
    SET NEW.estado = 'disponivel';
  END IF;
END$$

DELIMITER ;

-- ══════════════════════════════════════════════════════════
--  VIEW: resumo de stock por marca
-- ══════════════════════════════════════════════════════════
CREATE OR REPLACE VIEW v_stock_por_marca AS
SELECT
  marca,
  COUNT(*)                                   AS total_skus,
  SUM(stock)                                 AS total_unidades,
  SUM(stock * preco)                         AS valor_total,
  SUM(CASE WHEN estado = 'esgotado'    THEN 1 ELSE 0 END) AS esgotados,
  SUM(CASE WHEN estado = 'stock_baixo' THEN 1 ELSE 0 END) AS stock_baixo
FROM produtos
GROUP BY marca
ORDER BY valor_total DESC;

-- ══════════════════════════════════════════════════════════
--  VIEW: pedidos com nome do parceiro
-- ══════════════════════════════════════════════════════════
CREATE OR REPLACE VIEW v_pedidos_completos AS
SELECT
  p.id,
  p.referencia_externa,
  par.nome            AS parceiro_nome,
  par.localizacao     AS parceiro_local,
  par.manager,
  p.total,
  p.estado,
  p.criado_em,
  COUNT(pi.id)        AS total_itens
FROM pedidos p
LEFT JOIN parceiros par ON par.id = p.parceiro_id
LEFT JOIN pedido_itens pi ON pi.pedido_id = p.id
GROUP BY p.id, p.referencia_externa, par.nome, par.localizacao, par.manager, p.total, p.estado, p.criado_em
ORDER BY p.criado_em DESC;
