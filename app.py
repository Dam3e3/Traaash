import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, g, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.environ.get(
    "DATABASE_PATH",
    os.path.join(BASE_DIR, "database", "gameshop.db")
)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "cambia-esta-clave-en-produccion")
app.config["DATABASE"] = DATABASE

def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(DATABASE), exist_ok=True)
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    schema_path = os.path.join(BASE_DIR, "database", "schema.sql")
    with open(schema_path, encoding="utf-8") as f:
        db.executescript(f.read())
    db.commit()

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Inicia sesión para continuar.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped

@app.context_processor
def inject_cart_count():
    cart = session.get("cart", {})
    return {"cart_count": sum(int(q) for q in cart.values())}

@app.route("/")
def home():
    db = get_db()
    products = db.execute("""
        SELECT p.*, c.name AS category_name
        FROM products p LEFT JOIN categories c ON c.id = p.category_id
        WHERE p.active = 1 ORDER BY p.created_at DESC LIMIT 8
    """).fetchall()
    return render_template("index.html", products=products)

@app.route("/catalogo")
def catalog():
    db = get_db()
    search = request.args.get("q", "").strip()
    category_id = request.args.get("category", "").strip()
    sql = """SELECT p.*, c.name AS category_name FROM products p
             LEFT JOIN categories c ON c.id=p.category_id WHERE p.active=1"""
    params = []
    if search:
        sql += " AND (p.name LIKE ? OR p.description LIKE ? OR p.brand LIKE ?)"
        term = f"%{search}%"
        params += [term, term, term]
    if category_id.isdigit():
        sql += " AND p.category_id=?"
        params.append(int(category_id))
    sql += " ORDER BY p.name"
    products = db.execute(sql, params).fetchall()
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    return render_template("catalog.html", products=products, categories=categories,
                           search=search, selected_category=category_id)

@app.route("/producto/<int:product_id>")
def product_detail(product_id):
    product = get_db().execute("""
        SELECT p.*, c.name AS category_name FROM products p
        LEFT JOIN categories c ON c.id=p.category_id
        WHERE p.id=? AND p.active=1
    """, (product_id,)).fetchone()
    if not product:
        abort(404)
    platforms = get_db().execute("""
        SELECT pl.name FROM product_compatibility pc
        JOIN platforms pl ON pl.id=pc.platform_id WHERE pc.product_id=? ORDER BY pl.name
    """, (product_id,)).fetchall()
    return render_template("product.html", product=product, platforms=platforms)

@app.route("/registro", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Completa todos los campos. La contraseña debe tener al menos 8 caracteres.", "danger")
            return render_template("register.html")
        db = get_db()
        try:
            cur = db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'customer')",
                             (name, email, generate_password_hash(password)))
            db.commit()
            session.update(user_id=cur.lastrowid, user_name=name, role="customer")
            flash("Tu cuenta fue creada correctamente.", "success")
            return redirect(url_for("home"))
        except sqlite3.IntegrityError:
            flash("Ese correo ya está registrado.", "warning")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.update(user_id=user["id"], user_name=user["name"], role=user["role"])
            flash("Bienvenido a GameShop.", "success")
            return redirect(url_for("admin") if user["role"] == "admin" else url_for("home"))
        flash("Correo o contraseña incorrectos.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Has cerrado sesión.", "info")
    return redirect(url_for("home"))

@app.route("/carrito")
def cart():
    db = get_db()
    cart_data = session.get("cart", {})
    items, total = [], 0
    for product_id, quantity in cart_data.items():
        product = db.execute("SELECT * FROM products WHERE id=? AND active=1", (int(product_id),)).fetchone()
        if product:
            qty = int(quantity)
            subtotal = product["price"] * qty
            items.append({"product": product, "quantity": qty, "subtotal": subtotal})
            total += subtotal
    return render_template("cart.html", items=items, total=total)

@app.route("/carrito/agregar/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    product = get_db().execute("SELECT * FROM products WHERE id=? AND active=1", (product_id,)).fetchone()
    if not product:
        abort(404)
    try:
        quantity = max(1, int(request.form.get("quantity", 1)))
    except ValueError:
        quantity = 1
    cart_data = session.get("cart", {})
    current = int(cart_data.get(str(product_id), 0))
    if current + quantity > product["stock"]:
        flash("No hay suficientes unidades disponibles.", "warning")
    else:
        cart_data[str(product_id)] = current + quantity
        session["cart"] = cart_data
        flash("Producto agregado al carrito.", "success")
    return redirect(request.referrer or url_for("catalog"))

@app.route("/carrito/actualizar", methods=["POST"])
def update_cart():
    db = get_db()
    cart_data = session.get("cart", {})
    for key, value in request.form.items():
        if key.startswith("qty_"):
            product_id = key[4:]
            try:
                qty = max(0, int(value))
            except ValueError:
                qty = 1
            product = db.execute("SELECT stock FROM products WHERE id=?", (int(product_id),)).fetchone()
            if qty == 0 or not product:
                cart_data.pop(product_id, None)
            else:
                cart_data[product_id] = min(qty, product["stock"])
    session["cart"] = cart_data
    flash("Carrito actualizado.", "success")
    return redirect(url_for("cart"))

@app.route("/pedido/confirmar", methods=["GET", "POST"])
@login_required
def checkout():
    db = get_db()
    cart_data = session.get("cart", {})
    if not cart_data:
        flash("Tu carrito está vacío.", "warning")
        return redirect(url_for("catalog"))
    if request.method == "POST":
        address = request.form.get("address", "").strip()
        if not address:
            flash("Ingresa una dirección de entrega.", "danger")
            return render_template("checkout.html")
        try:
            db.execute("BEGIN")
            total = 0
            order_lines = []
            for product_id, quantity in cart_data.items():
                product = db.execute("SELECT * FROM products WHERE id=? AND active=1", (int(product_id),)).fetchone()
                qty = int(quantity)
                if not product or product["stock"] < qty:
                    raise ValueError("El inventario cambió. Revisa tu carrito.")
                subtotal = product["price"] * qty
                total += subtotal
                order_lines.append((product, qty, subtotal))
            cur = db.execute("""INSERT INTO orders(user_id,total,delivery_address,payment_method,status)
                                VALUES(?,?,?,'Contraentrega','Pendiente')""",
                             (session["user_id"], total, address))
            order_id = cur.lastrowid
            for product, qty, subtotal in order_lines:
                db.execute("""INSERT INTO order_items(order_id,product_id,quantity,unit_price,subtotal)
                              VALUES(?,?,?,?,?)""",
                           (order_id, product["id"], qty, product["price"], subtotal))
                db.execute("UPDATE products SET stock=stock-? WHERE id=?", (qty, product["id"]))
            db.commit()
            session["cart"] = {}
            flash(f"Pedido #{order_id} registrado correctamente.", "success")
            return redirect(url_for("home"))
        except (ValueError, sqlite3.Error) as exc:
            db.rollback()
            flash(str(exc) or "No fue posible registrar el pedido.", "danger")
    return render_template("checkout.html")

@app.route("/admin")
@admin_required
def admin():
    db = get_db()
    products = db.execute("""SELECT p.*, c.name AS category_name FROM products p
                             LEFT JOIN categories c ON c.id=p.category_id ORDER BY p.id DESC""").fetchall()
    orders = db.execute("""SELECT o.*, u.name AS customer FROM orders o
                           JOIN users u ON u.id=o.user_id ORDER BY o.id DESC LIMIT 10""").fetchall()
    return render_template("admin.html", products=products, orders=orders)

@app.route("/admin/producto/nuevo", methods=["GET", "POST"])
@app.route("/admin/producto/<int:product_id>/editar", methods=["GET", "POST"])
@admin_required
def product_form(product_id=None):
    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone() if product_id else None
    if product_id and not product:
        abort(404)
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    platforms = db.execute("SELECT * FROM platforms ORDER BY name").fetchall()
    selected = set()
    if product:
        selected = {r["platform_id"] for r in db.execute(
            "SELECT platform_id FROM product_compatibility WHERE product_id=?", (product_id,)).fetchall()}
    if request.method == "POST":
        try:
            name = request.form["name"].strip()
            price = float(request.form["price"])
            stock = int(request.form["stock"])
            category_id = int(request.form["category_id"])
            if not name or price < 0 or stock < 0:
                raise ValueError()
            values = (name, request.form.get("description","").strip(),
                      request.form.get("brand","").strip(), category_id,
                      request.form.get("condition","Nuevo"), price, stock,
                      request.form.get("image_url","").strip())
            if product:
                db.execute("""UPDATE products SET name=?,description=?,brand=?,category_id=?,
                              condition=?,price=?,stock=?,image_url=? WHERE id=?""", values + (product_id,))
                db.execute("DELETE FROM product_compatibility WHERE product_id=?", (product_id,))
                saved_id = product_id
            else:
                cur = db.execute("""INSERT INTO products(name,description,brand,category_id,condition,price,stock,image_url)
                                    VALUES(?,?,?,?,?,?,?,?)""", values)
                saved_id = cur.lastrowid
            for platform_id in request.form.getlist("platforms"):
                db.execute("INSERT INTO product_compatibility(product_id,platform_id) VALUES(?,?)",
                           (saved_id, int(platform_id)))
            db.commit()
            flash("Producto guardado correctamente.", "success")
            return redirect(url_for("admin"))
        except (ValueError, KeyError, sqlite3.IntegrityError):
            db.rollback()
            flash("Revisa los datos: nombre, categoría, precio y stock son obligatorios y válidos.", "danger")
    return render_template("product_form.html", product=product, categories=categories,
                           platforms=platforms, selected=selected)

@app.route("/admin/producto/<int:product_id>/eliminar", methods=["POST"])
@admin_required
def delete_product(product_id):
    db = get_db()
    db.execute("UPDATE products SET active=0 WHERE id=?", (product_id,))
    db.commit()
    flash("Producto retirado del catálogo.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/pedido/<int:order_id>/estado", methods=["POST"])
@admin_required
def update_order_status(order_id):
    status = request.form.get("status")
    if status not in ("Pendiente", "Confirmado", "Enviado", "Entregado", "Cancelado"):
        abort(400)
    db = get_db()
    db.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
    db.commit()
    flash("Estado del pedido actualizado.", "success")
    return redirect(url_for("admin"))

@app.cli.command("init-db")
def init_db_command():
    init_db()
    print("Base de datos inicializada.")

@app.cli.command("create-admin")
def create_admin_command():
    email = os.environ.get("ADMIN_EMAIL")
    password = os.environ.get("ADMIN_PASSWORD")
    if not email or not password:
        raise SystemExit("Define ADMIN_EMAIL y ADMIN_PASSWORD como variables de entorno.")
    db = get_db()
    db.execute("""INSERT INTO users(name,email,password_hash,role)
                  VALUES('Administrador',?,?, 'admin')""",
               (email.lower(), generate_password_hash(password)))
    db.commit()
    print("Administrador creado.")

if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)
