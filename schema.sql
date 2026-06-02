CREATE TABLE IF NOT EXISTS drinks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL CHECK(type IN ('咖啡', '茶饮', '果汁', '冰沙', '其他')),
    price INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    stock INTEGER NOT NULL DEFAULT 0,
    threshold INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS drink_ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    drink_id INTEGER NOT NULL,
    ingredient_id INTEGER NOT NULL,
    amount INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (drink_id) REFERENCES drinks(id) ON DELETE CASCADE,
    FOREIGN KEY (ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE,
    UNIQUE(drink_id, ingredient_id)
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    total INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    drink_id INTEGER NOT NULL,
    drink_name TEXT NOT NULL,
    drink_type TEXT NOT NULL,
    price INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    subtotal INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);

INSERT OR IGNORE INTO ingredients (name, stock, threshold) VALUES
('咖啡豆', 5000, 1000),
('牛奶', 10000, 2000),
('红茶', 3000, 500),
('绿茶', 3000, 500),
('橙子', 8000, 1500),
('苹果', 8000, 1500),
('芒果', 6000, 1000),
('冰块', 20000, 5000),
('糖浆', 5000, 800),
('蜂蜜', 3000, 500);

INSERT OR IGNORE INTO drinks (name, type, price, active) VALUES
('美式咖啡', '咖啡', 2200, 1),
('拿铁', '咖啡', 2800, 1),
('卡布奇诺', '咖啡', 2800, 1),
('摩卡', '咖啡', 3200, 1),
('红茶拿铁', '茶饮', 2600, 1),
('绿茶拿铁', '茶饮', 2600, 1),
('鲜榨橙汁', '果汁', 2500, 1),
('鲜榨苹果汁', '果汁', 2200, 1),
('芒果冰沙', '冰沙', 2800, 1),
('摩卡冰沙', '冰沙', 3000, 1);

INSERT OR IGNORE INTO drink_ingredients (drink_id, ingredient_id, amount) VALUES
(1, 1, 20),
(2, 1, 20), (2, 2, 250),
(3, 1, 20), (3, 2, 150),
(4, 1, 20), (4, 2, 200), (4, 9, 15),
(5, 3, 15), (5, 2, 250),
(6, 4, 15), (6, 2, 250),
(7, 5, 300),
(8, 6, 300),
(9, 7, 200), (9, 8, 150), (9, 10, 20),
(10, 1, 20), (10, 2, 100), (10, 8, 150), (10, 9, 15);
