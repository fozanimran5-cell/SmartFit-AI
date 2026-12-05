import uuid

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.ai.analytics_and_matching import recommend_products_ai
from app.extensions import db
from app.models import CartItem, Order, OrderItem, Product, ProductCategory, ProductReview, WishlistItem
from app.services.notifications import create_notification

store_bp = Blueprint("store", __name__, url_prefix="/store")

FREE_SHIPPING_THRESHOLD = 10000
STANDARD_SHIPPING_PKR = 350


@store_bp.route("/")
def catalog():
    search = request.args.get("search", "").strip()
    category_slug = request.args.get("category", "").strip()
    goal = request.args.get("goal", "").strip()
    sort_by = request.args.get("sort", "featured").strip()

    query = Product.query.filter_by(is_active=True)

    if search:
        like_pat = f"%{search}%"
        query = query.filter(
            db.or_(
                Product.name.ilike(like_pat),
                Product.short_description.ilike(like_pat),
                Product.description.ilike(like_pat),
                Product.fitness_goal.ilike(like_pat),
            )
        )

    if category_slug and category_slug.lower() != "all":
        query = query.join(Product.category).filter(ProductCategory.slug == category_slug)

    if goal and goal.lower() != "all":
        query = query.filter(Product.fitness_goal.ilike(f"%{goal}%"))

    if sort_by == "price_asc":
        query = query.order_by(Product.price_pkr.asc())
    elif sort_by == "price_desc":
        query = query.order_by(Product.price_pkr.desc())
    elif sort_by == "rating":
        query = query.order_by(Product.average_rating.desc())
    else:
        query = query.order_by(Product.is_featured.desc(), Product.average_rating.desc())

    products = query.all()
    categories = ProductCategory.query.order_by(ProductCategory.name).all()

    wishlist_ids = set()
    if current_user.is_authenticated:
        wishlist_ids = {w.product_id for w in WishlistItem.query.filter_by(user_id=current_user.id).all()}

    ai_recs = []
    if request.args.get("ai_pick") == "1":
        ai_goal = request.args.get("ai_goal", "Muscle Building")
        ai_budget = request.args.get("ai_budget", type=int) or 15000
        ai_level = request.args.get("ai_level", "Intermediate")
        ai_cat = request.args.get("ai_cat", "Any")
        ai_recs = recommend_products_ai(ai_goal, ai_budget, ai_level, ai_cat, top_k=4)

    return render_template(
        "store/catalog.html",
        products=products,
        categories=categories,
        wishlist_ids=wishlist_ids,
        ai_recs=ai_recs,
        filters={"search": search, "category": category_slug, "goal": goal, "sort": sort_by},
    )


@store_bp.route("/product/<int:product_id>")
def product_detail(product_id: int):
    product = Product.query.get_or_404(product_id)
    reviews = ProductReview.query.filter_by(product_id=product.id).order_by(ProductReview.created_at.desc()).all()
    in_wishlist = False
    if current_user.is_authenticated:
        in_wishlist = WishlistItem.query.filter_by(user_id=current_user.id, product_id=product.id).first() is not None
    related = (
        Product.query.filter(Product.category_id == product.category_id, Product.id != product.id, Product.is_active.is_(True))
        .limit(3)
        .all()
    )
    return render_template(
        "store/product_detail.html",
        product=product,
        reviews=reviews,
        in_wishlist=in_wishlist,
        related=related,
    )


@store_bp.route("/product/<int:product_id>/review", methods=["POST"])
@login_required
def add_product_review(product_id: int):
    product = Product.query.get_or_404(product_id)
    rating = min(5, max(1, request.form.get("rating", type=int) or 5))
    comment = (request.form.get("comment") or "").strip()
    if len(comment) < 4:
        flash("Please write at least 4 characters for your product review.", "danger")
        return redirect(url_for("store.product_detail", product_id=product.id))

    db.session.add(ProductReview(product_id=product.id, user_id=current_user.id, rating=rating, comment=comment))
    db.session.flush()
    product.recalculate_rating()
    db.session.commit()
    flash("Product review posted!", "success")
    return redirect(url_for("store.product_detail", product_id=product.id))


@store_bp.route("/cart")
@login_required
def cart():
    items = CartItem.query.filter_by(user_id=current_user.id).all()
    subtotal = sum(i.product.price_pkr * i.quantity for i in items if i.product)
    shipping = 0 if (subtotal == 0 or subtotal >= FREE_SHIPPING_THRESHOLD) else STANDARD_SHIPPING_PKR
    total = subtotal + shipping
    return render_template("store/cart.html", cart_items=items, subtotal=subtotal, shipping=shipping, total=total)


@store_bp.route("/cart/add/<int:product_id>", methods=["POST"])
@login_required
def add_to_cart(product_id: int):
    product = Product.query.filter_by(id=product_id, is_active=True).first_or_404()
    qty = max(1, request.form.get("quantity", type=int) or 1)
    if product.stock < 1:
        flash("This product is currently out of stock.", "warning")
        return redirect(request.referrer or url_for("store.catalog"))

    item = CartItem.query.filter_by(user_id=current_user.id, product_id=product.id).first()
    if item:
        new_qty = min(product.stock, item.quantity + qty)
        item.quantity = new_qty
    else:
        db.session.add(CartItem(user_id=current_user.id, product_id=product.id, quantity=min(product.stock, qty)))
    db.session.commit()
    flash(f"Added '{product.name}' to your cart.", "success")
    return redirect(request.referrer or url_for("store.cart"))


@store_bp.route("/cart/update/<int:item_id>", methods=["POST"])
@login_required
def update_cart_item(item_id: int):
    item = CartItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    action = request.form.get("action", "set")
    if action == "inc":
        item.quantity = min(item.product.stock, item.quantity + 1)
    elif action == "dec":
        item.quantity -= 1
    else:
        item.quantity = request.form.get("quantity", type=int) or 1

    if item.quantity <= 0:
        db.session.delete(item)
        flash("Item removed from cart.", "info")
    else:
        item.quantity = min(item.product.stock, item.quantity)
    db.session.commit()
    return redirect(url_for("store.cart"))


@store_bp.route("/cart/remove/<int:item_id>", methods=["POST"])
@login_required
def remove_cart_item(item_id: int):
    item = CartItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    flash("Removed item from cart.", "info")
    return redirect(url_for("store.cart"))


@store_bp.route("/wishlist")
@login_required
def wishlist():
    items = WishlistItem.query.filter_by(user_id=current_user.id).order_by(WishlistItem.created_at.desc()).all()
    return render_template("store/wishlist.html", wishlist_items=items)


@store_bp.route("/wishlist/toggle/<int:product_id>", methods=["POST"])
@login_required
def toggle_wishlist(product_id: int):
    product = Product.query.get_or_404(product_id)
    existing = WishlistItem.query.filter_by(user_id=current_user.id, product_id=product.id).first()
    if existing:
        db.session.delete(existing)
        flash(f"Removed '{product.name}' from wishlist.", "info")
    else:
        db.session.add(WishlistItem(user_id=current_user.id, product_id=product.id))
        flash(f"Saved '{product.name}' to your wishlist.", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("store.catalog"))


@store_bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    if not cart_items:
        flash("Your cart is empty. Add products before checking out.", "warning")
        return redirect(url_for("store.catalog"))

    subtotal = sum(i.product.price_pkr * i.quantity for i in cart_items)
    shipping = 0 if subtotal >= FREE_SHIPPING_THRESHOLD else STANDARD_SHIPPING_PKR
    total = subtotal + shipping

    if request.method == "POST":
        shipping_name = (request.form.get("shipping_name") or "").strip()
        shipping_phone = (request.form.get("shipping_phone") or "").strip()
        shipping_city = (request.form.get("shipping_city") or "").strip()
        shipping_address = (request.form.get("shipping_address") or "").strip()
        payment_method = request.form.get("payment_method", "cod")
        notes = (request.form.get("notes") or "").strip()

        if len(shipping_name) < 2 or len(shipping_phone) < 7 or len(shipping_city) < 2 or len(shipping_address) < 6:
            flash("Please complete all shipping name, phone, city, and address fields.", "danger")
            return render_template("store/checkout.html", cart_items=cart_items, subtotal=subtotal, shipping=shipping, total=total)

        for ci in cart_items:
            if ci.product.stock < ci.quantity:
                flash(f"Insufficient stock for {ci.product.name} (available: {ci.product.stock}).", "danger")
                return redirect(url_for("store.cart"))

        # Clearly label Cash on Delivery vs Simulated Online Card Demo (never falsely claim real gateway billing)
        if payment_method == "simulated_card":
            pay_status = "simulated_paid"
            order_status = "confirmed"
        else:
            payment_method = "cod"
            pay_status = "unpaid_cod"
            order_status = "pending"

        order = Order(
            order_number=f"ORD-{uuid.uuid4().hex[:7].upper()}",
            user_id=current_user.id,
            shipping_name=shipping_name,
            shipping_phone=shipping_phone,
            shipping_city=shipping_city,
            shipping_address=shipping_address,
            payment_method=payment_method,
            payment_status=pay_status,
            status=order_status,
            subtotal_pkr=subtotal,
            shipping_pkr=shipping,
            total_pkr=total,
            notes=notes,
        )
        db.session.add(order)
        db.session.flush()

        for ci in cart_items:
            line_total = ci.product.price_pkr * ci.quantity
            db.session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=ci.product_id,
                    product_name=ci.product.name,
                    unit_price_pkr=ci.product.price_pkr,
                    quantity=ci.quantity,
                    line_total_pkr=line_total,
                )
            )
            ci.product.stock -= ci.quantity
            db.session.delete(ci)

        create_notification(
            current_user.id,
            "Order Placed",
            f"Order {order.order_number} (PKR {total:,}) created ({'Simulated Card Demo' if payment_method == 'simulated_card' else 'Cash on Delivery'}).",
            category="order",
            link_url=f"/store/orders/{order.id}",
            commit=False,
        )
        db.session.commit()
        flash(f"Order {order.order_number} placed successfully!", "success")
        return redirect(url_for("store.order_detail", order_id=order.id))

    return render_template("store/checkout.html", cart_items=cart_items, subtotal=subtotal, shipping=shipping, total=total)


@store_bp.route("/orders")
@login_required
def order_history():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template("store/orders.html", orders=orders)


@store_bp.route("/orders/<int:order_id>")
@login_required
def order_detail(order_id: int):
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id and not current_user.is_admin:
        flash("You do not have access to that order.", "danger")
        return redirect(url_for("store.order_history"))
    return render_template("store/order_detail.html", order=order)


@store_bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@login_required
def cancel_order(order_id: int):
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id and not current_user.is_admin:
        flash("Unauthorized action.", "danger")
        return redirect(url_for("store.order_history"))
    if order.status not in {"pending", "confirmed"}:
        flash("Only pending or confirmed orders can be cancelled.", "warning")
        return redirect(url_for("store.order_detail", order_id=order.id))

    order.status = "cancelled"
    for item in order.items:
        if item.product:
            item.product.stock += item.quantity
    create_notification(
        order.user_id,
        "Order Cancelled",
        f"Order {order.order_number} has been cancelled and stock restored.",
        category="order",
        link_url=f"/store/orders/{order.id}",
        commit=False,
    )
    db.session.commit()
    flash(f"Order {order.order_number} cancelled.", "info")
    return redirect(url_for("store.order_detail", order_id=order.id))
