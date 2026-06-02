#!/usr/bin/env python3
import http.server
import sqlite3
import json
import urllib.parse
import datetime
import os
import re

DB_PATH = 'cafe.db'
SCHEMA_PATH = 'schema.sql'
VALID_DRINK_TYPES = ['咖啡', '茶饮', '果汁', '冰沙', '其他']

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('PRAGMA foreign_keys = ON')
    with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('PRAGMA foreign_keys = ON')
    conn.row_factory = sqlite3.Row
    return conn

def row_to_dict(row):
    return dict(row) if row else None

def rows_to_dict(rows):
    return [dict(row) for row in rows]

def parse_body(environ):
    length = int(environ.get('CONTENT_LENGTH', 0) or 0)
    if length == 0:
        return {}
    body = environ['wsgi.input'].read(length).decode('utf-8')
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return urllib.parse.parse_qs(body)

def json_response(data, status=200):
    return (
        str(status).encode(),
        [('Content-Type', 'application/json; charset=utf-8')],
        [json.dumps(data, ensure_ascii=False).encode('utf-8')]
    )

def error_response(message, status=400):
    return json_response({'error': message}, status)

def get_drinks(params):
    conn = get_db()
    rows = conn.execute('SELECT * FROM drinks ORDER BY id').fetchall()
    conn.close()
    return json_response(rows_to_dict(rows))

def post_drinks(params):
    data = params
    required = ['name', 'type', 'price']
    for field in required:
        if field not in data:
            return error_response(f'缺少字段: {field}')
    if data['type'] not in VALID_DRINK_TYPES:
        return error_response(f'类型必须是: {", ".join(VALID_DRINK_TYPES)}')
    try:
        price = int(data['price'])
        if price < 0:
            return error_response('售价必须是非负整数')
    except (ValueError, TypeError):
        return error_response('售价必须是整数')
    active = 1 if data.get('active', True) else 0
    conn = get_db()
    try:
        cur = conn.execute(
            'INSERT INTO drinks (name, type, price, active) VALUES (?, ?, ?, ?)',
            (data['name'], data['type'], price, active)
        )
        drink_id = cur.lastrowid
        if 'ingredients' in data and isinstance(data['ingredients'], list):
            for ing in data['ingredients']:
                conn.execute(
                    'INSERT OR REPLACE INTO drink_ingredients (drink_id, ingredient_id, amount) VALUES (?, ?, ?)',
                    (drink_id, ing['ingredient_id'], int(ing['amount']))
                )
        conn.commit()
        row = conn.execute('SELECT * FROM drinks WHERE id = ?', (drink_id,)).fetchone()
        conn.close()
        return json_response(row_to_dict(row), 201)
    except sqlite3.IntegrityError as e:
        conn.close()
        return error_response(f'数据错误: {str(e)}')

def put_drink(params, drink_id):
    data = params
    conn = get_db()
    drink = conn.execute('SELECT * FROM drinks WHERE id = ?', (drink_id,)).fetchone()
    if not drink:
        conn.close()
        return error_response('饮品不存在', 404)
    updates = []
    values = []
    if 'name' in data:
        updates.append('name = ?')
        values.append(data['name'])
    if 'type' in data:
        if data['type'] not in VALID_DRINK_TYPES:
            conn.close()
            return error_response(f'类型必须是: {", ".join(VALID_DRINK_TYPES)}')
        updates.append('type = ?')
        values.append(data['type'])
    if 'price' in data:
        try:
            price = int(data['price'])
            if price < 0:
                conn.close()
                return error_response('售价必须是非负整数')
            updates.append('price = ?')
            values.append(price)
        except (ValueError, TypeError):
            conn.close()
            return error_response('售价必须是整数')
    if 'active' in data:
        updates.append('active = ?')
        values.append(1 if data['active'] else 0)
    try:
        if updates:
            conn.execute(
                f'UPDATE drinks SET {", ".join(updates)} WHERE id = ?',
                values + [drink_id]
            )
        if 'ingredients' in data and isinstance(data['ingredients'], list):
            conn.execute('DELETE FROM drink_ingredients WHERE drink_id = ?', (drink_id,))
            for ing in data['ingredients']:
                conn.execute(
                    'INSERT OR REPLACE INTO drink_ingredients (drink_id, ingredient_id, amount) VALUES (?, ?, ?)',
                    (drink_id, ing['ingredient_id'], int(ing['amount']))
                )
        conn.commit()
        row = conn.execute('SELECT * FROM drinks WHERE id = ?', (drink_id,)).fetchone()
        conn.close()
        return json_response(row_to_dict(row))
    except sqlite3.IntegrityError as e:
        conn.close()
        return error_response(f'数据错误: {str(e)}')

def delete_drink(params, drink_id):
    conn = get_db()
    drink = conn.execute('SELECT * FROM drinks WHERE id = ?', (drink_id,)).fetchone()
    if not drink:
        conn.close()
        return error_response('饮品不存在', 404)
    conn.execute('DELETE FROM drink_ingredients WHERE drink_id = ?', (drink_id,))
    conn.execute('DELETE FROM drinks WHERE id = ?', (drink_id,))
    conn.commit()
    conn.close()
    return json_response({'success': True})

def get_drink_ingredients(params, drink_id):
    conn = get_db()
    rows = conn.execute('''
        SELECT di.ingredient_id, i.name, di.amount
        FROM drink_ingredients di
        JOIN ingredients i ON di.ingredient_id = i.id
        WHERE di.drink_id = ?
    ''', (drink_id,)).fetchall()
    conn.close()
    return json_response(rows_to_dict(rows))

def get_ingredients(params):
    conn = get_db()
    rows = conn.execute('SELECT * FROM ingredients ORDER BY id').fetchall()
    conn.close()
    return json_response(rows_to_dict(rows))

def post_ingredients(params):
    data = params
    required = ['name', 'stock', 'threshold']
    for field in required:
        if field not in data:
            return error_response(f'缺少字段: {field}')
    try:
        stock = int(data['stock'])
        threshold = int(data['threshold'])
        if stock < 0 or threshold < 0:
            return error_response('库存和阈值必须是非负整数')
    except (ValueError, TypeError):
        return error_response('库存和阈值必须是整数')
    conn = get_db()
    try:
        cur = conn.execute(
            'INSERT INTO ingredients (name, stock, threshold) VALUES (?, ?, ?)',
            (data['name'], stock, threshold)
        )
        ing_id = cur.lastrowid
        conn.commit()
        row = conn.execute('SELECT * FROM ingredients WHERE id = ?', (ing_id,)).fetchone()
        conn.close()
        return json_response(row_to_dict(row), 201)
    except sqlite3.IntegrityError as e:
        conn.close()
        return error_response(f'数据错误: {str(e)}')

def put_ingredient(params, ing_id):
    data = params
    conn = get_db()
    ing = conn.execute('SELECT * FROM ingredients WHERE id = ?', (ing_id,)).fetchone()
    if not ing:
        conn.close()
        return error_response('原料不存在', 404)
    updates = []
    values = []
    if 'name' in data:
        updates.append('name = ?')
        values.append(data['name'])
    if 'stock' in data:
        try:
            stock = int(data['stock'])
            if stock < 0:
                conn.close()
                return error_response('库存必须是非负整数')
            updates.append('stock = ?')
            values.append(stock)
        except (ValueError, TypeError):
            conn.close()
            return error_response('库存必须是整数')
    if 'threshold' in data:
        try:
            threshold = int(data['threshold'])
            if threshold < 0:
                conn.close()
                return error_response('阈值必须是非负整数')
            updates.append('threshold = ?')
            values.append(threshold)
        except (ValueError, TypeError):
            conn.close()
            return error_response('阈值必须是整数')
    try:
        if updates:
            conn.execute(
                f'UPDATE ingredients SET {", ".join(updates)} WHERE id = ?',
                values + [ing_id]
            )
        conn.commit()
        row = conn.execute('SELECT * FROM ingredients WHERE id = ?', (ing_id,)).fetchone()
        conn.close()
        return json_response(row_to_dict(row))
    except sqlite3.IntegrityError as e:
        conn.close()
        return error_response(f'数据错误: {str(e)}')

def delete_ingredient(params, ing_id):
    conn = get_db()
    ing = conn.execute('SELECT * FROM ingredients WHERE id = ?', (ing_id,)).fetchone()
    if not ing:
        conn.close()
        return error_response('原料不存在', 404)
    conn.execute('DELETE FROM drink_ingredients WHERE ingredient_id = ?', (ing_id,))
    conn.execute('DELETE FROM ingredients WHERE id = ?', (ing_id,))
    conn.commit()
    conn.close()
    return json_response({'success': True})

def check_stock(conn, items):
    insufficient = []
    for item in items:
        drink_id = item['drink_id']
        quantity = int(item['quantity'])
        ings = conn.execute('''
            SELECT i.id, i.name, i.stock, di.amount
            FROM drink_ingredients di
            JOIN ingredients i ON di.ingredient_id = i.id
            WHERE di.drink_id = ?
        ''', (drink_id,)).fetchall()
        for ing in ings:
            needed = ing['amount'] * quantity
            if ing['stock'] < needed:
                insufficient.append({
                    'ingredient_id': ing['id'],
                    'name': ing['name'],
                    'stock': ing['stock'],
                    'needed': needed,
                    'shortage': needed - ing['stock']
                })
    return insufficient

def post_orders(params):
    data = params
    if 'items' not in data or not isinstance(data['items'], list) or len(data['items']) == 0:
        return error_response('缺少订单项')
    conn = get_db()
    try:
        conn.execute('BEGIN TRANSACTION')
        items = []
        for item in data['items']:
            if 'drink_id' not in item or 'quantity' not in item:
                raise ValueError('每个订单项必须包含drink_id和quantity')
            drink = conn.execute('SELECT * FROM drinks WHERE id = ? AND active = 1', (item['drink_id'],)).fetchone()
            if not drink:
                raise ValueError(f'饮品不存在或未上架: {item["drink_id"]}')
            try:
                qty = int(item['quantity'])
                if qty <= 0:
                    raise ValueError('数量必须大于0')
            except (ValueError, TypeError):
                raise ValueError('数量必须是正整数')
            items.append({
                'drink_id': item['drink_id'],
                'quantity': qty,
                'drink': drink
            })
        insufficient = check_stock(conn, items)
        if insufficient:
            shortage_by_name = {i['name']: i['shortage'] for i in insufficient}
            conn.rollback()
            conn.close()
            return json_response({
                'error': '库存不足',
                'shortage': shortage_by_name,
                'details': insufficient
            }, 409)
        total = 0
        order_items = []
        for item in items:
            subtotal = item['drink']['price'] * item['quantity']
            total += subtotal
            order_items.append({
                'drink_id': item['drink']['id'],
                'drink_name': item['drink']['name'],
                'drink_type': item['drink']['type'],
                'price': item['drink']['price'],
                'quantity': item['quantity'],
                'subtotal': subtotal
            })
            ings = conn.execute('''
                SELECT ingredient_id, amount FROM drink_ingredients WHERE drink_id = ?
            ''', (item['drink']['id'],)).fetchall()
            for ing in ings:
                conn.execute(
                    'UPDATE ingredients SET stock = stock - ? WHERE id = ?',
                    (ing['amount'] * item['quantity'], ing['ingredient_id'])
                )
        cur = conn.execute(
            'INSERT INTO orders (total) VALUES (?)',
            (total,)
        )
        order_id = cur.lastrowid
        for oi in order_items:
            conn.execute(
                '''INSERT INTO order_items (order_id, drink_id, drink_name, drink_type, price, quantity, subtotal)
                   VALUES (?, ?, ?, ?, ?, ?, ?)''',
                (order_id, oi['drink_id'], oi['drink_name'], oi['drink_type'],
                 oi['price'], oi['quantity'], oi['subtotal'])
            )
        conn.commit()
        order = conn.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
        items_resp = conn.execute('SELECT * FROM order_items WHERE order_id = ?', (order_id,)).fetchall()
        conn.close()
        return json_response({
            'order': row_to_dict(order),
            'items': rows_to_dict(items_resp)
        }, 201)
    except Exception as e:
        conn.rollback()
        conn.close()
        return error_response(f'下单失败: {str(e)}')

def get_orders(params):
    conn = get_db()
    rows = conn.execute('SELECT * FROM orders ORDER BY created_at DESC LIMIT 100').fetchall()
    result = []
    for order in rows:
        items = conn.execute('SELECT * FROM order_items WHERE order_id = ?', (order['id'],)).fetchall()
        order_dict = row_to_dict(order)
        order_dict['items'] = rows_to_dict(items)
        result.append(order_dict)
    conn.close()
    return json_response(result)

def get_alerts(params):
    conn = get_db()
    rows = conn.execute('''
        SELECT *, (threshold - stock) as shortage
        FROM ingredients
        WHERE stock < threshold
        ORDER BY shortage DESC
    ''').fetchall()
    conn.close()
    return json_response(rows_to_dict(rows))

def get_today_stats(params):
    conn = get_db()
    today = datetime.date.today().strftime('%Y-%m-%d')
    row = conn.execute('''
        SELECT COALESCE(SUM(total), 0) as revenue,
               COALESCE(SUM(quantity), 0) as count
        FROM orders o
        LEFT JOIN order_items oi ON o.id = oi.order_id
        WHERE DATE(o.created_at) = ?
    ''', (today,)).fetchone()
    conn.close()
    return json_response(row_to_dict(row))

def get_month_stats(params):
    conn = get_db()
    today = datetime.date.today()
    month_start = today.replace(day=1).strftime('%Y-%m-%d')
    next_month = (today.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
    month_end = next_month.strftime('%Y-%m-%d')
    rows = conn.execute('''
        SELECT drink_type,
               COALESCE(SUM(quantity), 0) as quantity,
               COALESCE(SUM(subtotal), 0) as revenue
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        WHERE DATE(o.created_at) >= ? AND DATE(o.created_at) < ?
        GROUP BY drink_type
        ORDER BY revenue DESC
    ''', (month_start, month_end)).fetchall()
    conn.close()
    return json_response(rows_to_dict(rows))

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        return self.handle_request('GET')

    def do_POST(self):
        return self.handle_request('POST')

    def do_PUT(self):
        return self.handle_request('PUT')

    def do_DELETE(self):
        return self.handle_request('DELETE')

    def handle_request(self, method):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        body_params = {}
        if method in ('POST', 'PUT'):
            length = int(self.headers.get('Content-Length', 0) or 0)
            if length > 0:
                raw = self.rfile.read(length)
                try:
                    body_params = json.loads(raw.decode('utf-8'))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    body_params = {}
        if path == '/' or path == '/index.html':
            self.serve_file('index.html')
            return
        if path.startswith('/api/'):
            self.handle_api(method, path, query, body_params)
            return
        self.send_error(404)

    def serve_file(self, filepath):
        if not os.path.exists(filepath):
            self.send_error(404)
            return
        with open(filepath, 'rb') as f:
            content = f.read()
        self.send_response(200)
        if filepath.endswith('.html'):
            self.send_header('Content-Type', 'text/html; charset=utf-8')
        elif filepath.endswith('.css'):
            self.send_header('Content-Type', 'text/css; charset=utf-8')
        elif filepath.endswith('.js'):
            self.send_header('Content-Type', 'application/javascript; charset=utf-8')
        self.send_header('Content-Length', len(content))
        self.end_headers()
        self.wfile.write(content)

    def handle_api(self, method, path, query, body):
        routes = [
            (r'^/api/drinks$', 'GET', get_drinks),
            (r'^/api/drinks$', 'POST', post_drinks),
            (r'^/api/drinks/(\d+)$', 'PUT', put_drink),
            (r'^/api/drinks/(\d+)$', 'DELETE', delete_drink),
            (r'^/api/drinks/(\d+)/ingredients$', 'GET', get_drink_ingredients),
            (r'^/api/ingredients$', 'GET', get_ingredients),
            (r'^/api/ingredients$', 'POST', post_ingredients),
            (r'^/api/ingredients/(\d+)$', 'PUT', put_ingredient),
            (r'^/api/ingredients/(\d+)$', 'DELETE', delete_ingredient),
            (r'^/api/orders$', 'GET', get_orders),
            (r'^/api/orders$', 'POST', post_orders),
            (r'^/api/alerts$', 'GET', get_alerts),
            (r'^/api/stats/today$', 'GET', get_today_stats),
            (r'^/api/stats/month$', 'GET', get_month_stats),
        ]
        for pattern, req_method, handler in routes:
            if method == req_method:
                m = re.match(pattern, path)
                if m:
                    args = [int(x) for x in m.groups()]
                    if method == 'GET':
                        status, headers, body_chunks = handler(query, *args) if args else handler(query)
                    else:
                        status, headers, body_chunks = handler(body, *args) if args else handler(body)
                    self.send_response(int(status))
                    for k, v in headers:
                        self.send_header(k, v)
                    self.end_headers()
                    for chunk in body_chunks:
                        self.wfile.write(chunk)
                    return
        self.send_error(404)

    def send_response(self, code, message=None):
        if message is None:
            if code in self.responses:
                message = self.responses[code][0]
            else:
                message = ''
        self.send_response_only(code, message)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

if __name__ == '__main__':
    init_db()
    PORT = 4927
    server = http.server.HTTPServer(('0.0.0.0', PORT), Handler)
    print(f'咖啡馆点单系统已启动: http://localhost:{PORT}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务已停止')
        server.server_close()
