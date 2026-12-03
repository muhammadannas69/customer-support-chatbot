
import os
import secrets

from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, jsonify,
    session, redirect, url_for
)
from functools import wraps
from werkzeug.security import check_password_hash
from chatbot import get_chat_response
from database import (
    init_db,
    create_conversation,
    list_conversations,
    get_history,
    save_message,
    clear_history,
    delete_conversation,
    conversation_exists,
    get_products,
    add_product,
    update_product,
    delete_product,
)

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "FLASK_SECRET_KEY is missing. Add it to your .env file."
    )

init_db()

def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))

        return function(*args, **kwargs)

    return wrapper

def get_owner_id():
    if "owner_id" not in session:
        session["owner_id"] = secrets.token_urlsafe(24)

    return session["owner_id"]


def get_active_conversation():
    owner_id = get_owner_id()
    conversation_id = session.get("conversation_id")

    if conversation_id and conversation_exists(
        conversation_id, owner_id
    ):
        return conversation_id

    conversation_id = secrets.token_urlsafe(24)

    create_conversation(conversation_id, owner_id)
    session["conversation_id"] = conversation_id

    return conversation_id

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        admin_username = os.getenv("ADMIN_USERNAME")
        password_hash = os.getenv("ADMIN_PASSWORD_HASH")

        if (
            admin_username
            and password_hash
            and username == admin_username
            and check_password_hash(password_hash, password)
        ):
            session["is_admin"] = True
            return redirect(url_for("admin_dashboard"))

        return render_template(
            "admin_login.html",
            error="Invalid username or password."
        )

    return render_template("admin_login.html")



@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin_dashboard():

    error = None

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()

        try:
            price = float(request.form.get("price", ""))
            stock = int(request.form.get("stock", ""))

            if not name or not category:
                raise ValueError("Name and category are required.")

            if price < 0 or stock < 0:
                raise ValueError("Price and stock cannot be negative.")

            add_product(
                name, category, description,
                price, stock, image_url
            )

            return redirect(url_for("admin_dashboard"))

        except ValueError as e:
            error = str(e) or "Please enter valid price and stock."

    products = get_products()

    return render_template(
        "admin_dashboard.html",
        products=products,
        error=error
    )

@app.route("/products")
def products_page():
    products = get_products()
    return render_template("products.html", products=products)


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))

@app.route("/")
def home():
    get_active_conversation()
    return render_template("index.html")


@app.route("/api/history", methods=["GET"])
def chat_history():
    conversation_id = get_active_conversation()
    return jsonify({"history": get_history(conversation_id)})


@app.route("/api/conversations", methods=["GET"])
def conversations():
    owner_id = get_owner_id()
    active_id = get_active_conversation()

    return jsonify({
        "conversations": list_conversations(owner_id),
        "active_id": active_id,
    })


@app.route("/api/conversations/<conversation_id>", methods=["POST"])
def open_conversation(conversation_id):
    owner_id = get_owner_id()

    if not conversation_exists(conversation_id, owner_id):
        return jsonify({"error": "Conversation not found."}), 404

    session["conversation_id"] = conversation_id

    return jsonify({"success": True})

@app.route("/api/new-chat", methods=["POST"])
def new_chat():
    owner_id = get_owner_id()
    conversation_id = secrets.token_urlsafe(24)

    create_conversation(conversation_id, owner_id)
    session["conversation_id"] = conversation_id

    return jsonify({"success": True, "conversation_id": conversation_id})


@app.route("/api/clear-chat", methods=["POST"])
def clear_chat():
    conversation_id = get_active_conversation()

    clear_history(conversation_id)

    # Create a fresh conversation after deleting the old one.
    owner_id = get_owner_id()
    new_conversation_id = secrets.token_urlsafe(24)

    create_conversation(new_conversation_id, owner_id)
    session["conversation_id"] = new_conversation_id

    return jsonify({
        "success": True,
        "conversation_id": new_conversation_id
    })
    
@app.route("/api/delete-chat/<conversation_id>", methods=["DELETE"])
def delete_chat(conversation_id):
    owner_id = get_owner_id()

    deleted = delete_conversation(conversation_id, owner_id)

    if not deleted:
        return jsonify({"error": "Conversation not found."}), 404

    # If deleted conversation was active, create a fresh one.
    if session.get("conversation_id") == conversation_id:
        new_id = secrets.token_urlsafe(24)
        create_conversation(new_id, owner_id)
        session["conversation_id"] = new_id

    return jsonify({"success": True})


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")

    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Please enter a message."}), 400

    message = message.strip()

    if len(message) > 2000:
        return jsonify({"error": "Message is too long."}), 400

    conversation_id = get_active_conversation()
    history = get_history(conversation_id, limit=8)

    try:
        reply = get_chat_response(message, history)

        save_message(conversation_id, "user", message)
        save_message(conversation_id, "assistant", reply)

        return jsonify({"reply": reply})

    except Exception:
        app.logger.exception("Chatbot request failed")
        return jsonify({
            "error": "The chatbot is temporarily unavailable. Please try again."
        }), 500


@app.route("/admin/edit/<int:product_id>", methods=["POST"])
@admin_required
def edit_product_route(product_id):
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()
    image_url = request.form.get("image_url", "").strip()

    try:
        price = float(request.form.get("price", ""))
        stock = int(request.form.get("stock", ""))

        if not name or not category or price < 0 or stock < 0:
            raise ValueError()

        updated = update_product(
            product_id, name, category, description,
            price, stock, image_url
        )

        if not updated:
            return "Product not found", 404

        return redirect(url_for("admin_dashboard"))

    except ValueError:
        return "Invalid product information", 400


@app.route("/admin/delete/<int:product_id>", methods=["POST"])
@admin_required
def delete_product_route(product_id):
    deleted = delete_product(product_id)

    if not deleted:
        return "Product not found", 404

    return redirect(url_for("admin_dashboard"))

if __name__ == "__main__":
    app.run(debug=True)
