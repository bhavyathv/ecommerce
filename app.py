import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-secret-key")

db_url = os.getenv("DATABASE_URL")

if not db_url:
    raise RuntimeError("DATABASE_URL is missing. Check Render Environment Variables.")

if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
if db_url.startswith("postgresql://"):
    db_url = db_url.replace(
        "postgresql://",
        "postgresql+psycopg2://",
        1
    )
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="user", nullable=False)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, default="")
    category = db.Column(db.String(80), default="General")
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    image_url = db.Column(db.String(500), default="")

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), default="Placed")
    address = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    customer = db.relationship("User", backref="orders")

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product_name = db.Column(db.String(140), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    order = db.relationship("Order", backref=db.backref("items", cascade="all, delete-orphan"))

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.", "info")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "error")
            return redirect(url_for("index"))
        return fn(*args, **kwargs)
    return wrapper

def cart_data():
    cart = session.get("cart", {})
    items, total = [], 0
    for pid, qty in cart.items():
        product = db.session.get(Product, int(pid))
        if product and int(qty) > 0:
            subtotal = product.price * int(qty)
            items.append({"product": product, "quantity": int(qty), "subtotal": subtotal})
            total += subtotal
    return items, total

@app.context_processor
def inject_globals():
    return {"cart_count": sum(int(q) for q in session.get("cart", {}).values())}

@app.route("/")
def index():
    products = Product.query.order_by(Product.id.desc()).limit(8).all()
    return render_template("index.html", products=products)

@app.route("/products")
def products():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    query = Product.query
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%"))
    if category:
        query = query.filter_by(category=category)
    return render_template("products.html", products=query.order_by(Product.name).all(),
                           categories=[c[0] for c in db.session.query(Product.category).distinct().all()],
                           q=q, selected_category=category)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email, password = (request.form.get(k, "").strip() for k in ("name", "email", "password"))
        if not name or not email or len(password) < 6:
            flash("Enter all details. Password must be at least 6 characters.", "error")
        elif User.query.filter_by(email=email.lower()).first():
            flash("An account with this email already exists.", "error")
        else:
            user = User(name=name, email=email.lower(), password=generate_password_hash(password))
            db.session.add(user); db.session.commit()
            session.update(user_id=user.id, user_name=user.name, role=user.role)
            flash("Account created successfully!", "success")
            return redirect(url_for("index"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            session.update(user_id=user.id, user_name=user.name, role=user.role)
            flash("Welcome back!", "success")
            return redirect(url_for("admin_dashboard") if user.role == "admin" else url_for("index"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
    product = db.session.get(Product, product_id)
    if not product or product.stock < 1:
        flash("This product is currently unavailable.", "error")
    else:
        cart = session.get("cart", {})
        cart[str(product_id)] = min(int(cart.get(str(product_id), 0)) + 1, product.stock)
        session["cart"] = cart
        flash("Added to your cart.", "success")
    return redirect(request.referrer or url_for("products"))

@app.route("/cart")
def cart():
    items, total = cart_data()
    return render_template("cart.html", items=items, total=total)

@app.post("/cart/update")
def update_cart():
    cart = session.get("cart", {})
    for pid in list(cart):
        try:
            qty = int(request.form.get(f"qty_{pid}", 0))
            product = db.session.get(Product, int(pid))
            if qty <= 0 or not product:
                cart.pop(pid, None)
            else:
                cart[pid] = min(qty, product.stock)
        except ValueError:
            pass
    session["cart"] = cart
    flash("Cart updated.", "success")
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    items, total = cart_data()
    if not items:
        flash("Your cart is empty.", "info")
        return redirect(url_for("products"))
    if request.method == "POST":
        address = request.form.get("address", "").strip()
        if len(address) < 10:
            flash("Please enter a complete delivery address.", "error")
            return render_template("checkout.html", items=items, total=total)
        # Recheck stock immediately before creating the order.
        for item in items:
            if item["quantity"] > item["product"].stock:
                flash(f"Not enough stock for {item['product'].name}.", "error")
                return redirect(url_for("cart"))
        order = Order(user_id=session["user_id"], total=total, address=address)
        db.session.add(order); db.session.flush()
        for item in items:
            p = item["product"]
            p.stock -= item["quantity"]
            db.session.add(OrderItem(order_id=order.id, product_id=p.id, product_name=p.name,
                                     quantity=item["quantity"], price=p.price))
        db.session.commit()
        session["cart"] = {}
        flash(f"Order #{order.id} placed! Payment method: Cash on Delivery.", "success")
        return redirect(url_for("my_orders"))
    return render_template("checkout.html", items=items, total=total)

@app.route("/orders")
@login_required
def my_orders():
    orders = Order.query.filter_by(user_id=session["user_id"]).order_by(Order.created_at.desc()).all()
    return render_template("orders.html", orders=orders, admin=False)

@app.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    return render_template("admin/dashboard.html", products=Product.query.count(),
                           orders=Order.query.count(), users=User.query.count(),
                           revenue=db.session.query(db.func.sum(Order.total)).scalar() or 0,
                           recent=Order.query.order_by(Order.created_at.desc()).limit(8).all())

@app.route("/admin/products", methods=["GET", "POST"])
@login_required
@admin_required
def admin_products():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        try:
            price, stock = float(request.form.get("price", 0)), int(request.form.get("stock", 0))
        except ValueError:
            price, stock = -1, -1
        if not name or price <= 0 or stock < 0:
            flash("Enter a product name, positive price and valid stock.", "error")
        else:
            p = Product(name=name, description=request.form.get("description", ""),
                        category=request.form.get("category", "General").strip() or "General",
                        price=price, stock=stock, image_url=request.form.get("image_url", "").strip())
            db.session.add(p); db.session.commit()
            flash("Product added.", "success")
        return redirect(url_for("admin_products"))
    return render_template("admin/products.html", products=Product.query.order_by(Product.id.desc()).all())

@app.post("/admin/products/<int:pid>/delete")
@login_required
@admin_required
def delete_product(pid):
    p = db.session.get(Product, pid)
    if p:
        db.session.delete(p); db.session.commit(); flash("Product deleted.", "success")
    return redirect(url_for("admin_products"))

@app.route("/admin/orders")
@login_required
@admin_required
def admin_orders():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template("orders.html", orders=orders, admin=True)

@app.post("/admin/orders/<int:oid>/status")
@login_required
@admin_required
def update_order_status(oid):
    order = db.session.get(Order, oid)
    status = request.form.get("status")
    if order and status in {"Placed", "Processing", "Shipped", "Delivered", "Cancelled"}:
        order.status = status; db.session.commit(); flash("Order status updated.", "success")
    return redirect(url_for("admin_orders"))

# JSON API endpoints: useful for integrations and testing with Postman.
@app.get("/api/products")
def api_products():
    data = Product.query.order_by(Product.id.desc()).all()
    return jsonify([{"id": p.id, "name": p.name, "description": p.description,
                     "category": p.category, "price": p.price, "stock": p.stock,
                     "image_url": p.image_url} for p in data])

@app.get("/api/products/<int:pid>")
def api_product(pid):
    p = db.session.get(Product, pid)
    if not p: return jsonify({"error": "Product not found"}), 404
    return jsonify({"id": p.id, "name": p.name, "description": p.description,
                    "category": p.category, "price": p.price, "stock": p.stock,
                    "image_url": p.image_url})

@app.get("/api/orders")
@login_required
def api_orders():
    orders = Order.query.filter_by(user_id=session["user_id"]).all()
    return jsonify([{"id": o.id, "total": o.total, "status": o.status,
                     "address": o.address, "created_at": o.created_at.isoformat() if o.created_at else None}
                    for o in orders])

@app.get("/health")
def health():
    return jsonify({"status": "ok", "app": "Cartora"})

with app.app_context():
    db.create_all()
    # Seed demo products only when the product table is empty.
    if Product.query.count() == 0:
        samples = [
            Product(name="Everyday Tote Bag", description="A simple roomy tote for everyday essentials.", category="Accessories", price=899, stock=12, image_url="https://images.unsplash.com/photo-1544816155-12df9643f363?w=800"),
            Product(name="Ceramic Coffee Mug", description="Minimal ceramic mug for your coffee moments.", category="Home", price=299, stock=20, image_url="https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?w=800"),
            Product(name="Wireless Headphones", description="Comfortable headphones for music and calls.", category="Electronics", price=1499, stock=8, image_url="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=800"),
            Product(name="Classic Wrist Watch", description="A clean everyday watch design.", category="Accessories", price=1199, stock=10, image_url="https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800"),
            Product(name="Desk Plant", description="A little green touch for your workspace.", category="Home", price=349, stock=15, image_url="https://images.unsplash.com/photo-1485955900006-10f4d324d411?w=800"),
            Product(name="Running Sneakers", description="Lightweight shoes for daily movement.", category="Fashion", price=1899, stock=7, image_url="https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800")
        ]
        db.session.add_all(samples); db.session.commit()

if __name__ == "__main__":
    app.run(debug=True)
