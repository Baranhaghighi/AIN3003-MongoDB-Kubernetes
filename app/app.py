import os
from bson import ObjectId
from flask import Flask, jsonify, request
from pymongo import MongoClient
from pymongo.errors import PyMongoError

app = Flask(__name__)

# The connection string must be provided through the environment.
# In Kubernetes, it is read from the mongodb-secret Secret.
MONGO_URI = os.environ["MONGO_URI"]

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client["BOOKSTORE"]
books = db["books"]


def serialize_book(book):
    book["_id"] = str(book["_id"])
    return book


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "BOOKSTORE API is running",
        "endpoints": [
            "GET /books",
            "GET /books/<id>",
            "POST /books",
            "PUT /books/<id>",
            "DELETE /books/<id>"
        ]
    })


@app.route("/health", methods=["GET"])
def health():
    try:
        client.admin.command("ping")
        return jsonify({"status": "healthy", "database": "connected"}), 200
    except PyMongoError:
        return jsonify({"status": "unhealthy", "database": "disconnected"}), 503


@app.route("/books", methods=["GET"])
def get_books():
    try:
        result = [serialize_book(book) for book in books.find()]
        return jsonify(result), 200
    except PyMongoError as error:
        app.logger.exception("Failed to retrieve books")
        return jsonify({"error": "Database operation failed"}), 500


@app.route("/books/<book_id>", methods=["GET"])
def get_book(book_id):
    try:
        if not ObjectId.is_valid(book_id):
            return jsonify({"error": "Invalid book ID"}), 400

        book = books.find_one({"_id": ObjectId(book_id)})

        if book is None:
            return jsonify({"error": "Book not found"}), 404

        return jsonify(serialize_book(book)), 200
    except PyMongoError:
        app.logger.exception("Failed to retrieve book")
        return jsonify({"error": "Database operation failed"}), 500


@app.route("/books", methods=["POST"])
def create_book():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "A JSON book object is required"}), 400

    try:
        result = books.insert_one(data)
        return jsonify({
            "message": "Book created successfully",
            "id": str(result.inserted_id)
        }), 201
    except PyMongoError:
        app.logger.exception("Failed to create book")
        return jsonify({"error": "Database operation failed"}), 500


@app.route("/books/<book_id>", methods=["PUT"])
def update_book(book_id):
    data = request.get_json(silent=True)

    if not ObjectId.is_valid(book_id):
        return jsonify({"error": "Invalid book ID"}), 400

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "A JSON update object is required"}), 400

    data.pop("_id", None)
    if not data:
        return jsonify({"error": "At least one updatable field is required"}), 400

    try:
        result = books.update_one(
            {"_id": ObjectId(book_id)},
            {"$set": data}
        )

        if result.matched_count == 0:
            return jsonify({"error": "Book not found"}), 404

        return jsonify({"message": "Book updated successfully"}), 200
    except PyMongoError:
        app.logger.exception("Failed to update book")
        return jsonify({"error": "Database operation failed"}), 500


@app.route("/books/<book_id>", methods=["DELETE"])
def delete_book(book_id):
    if not ObjectId.is_valid(book_id):
        return jsonify({"error": "Invalid book ID"}), 400

    try:
        result = books.delete_one({"_id": ObjectId(book_id)})

        if result.deleted_count == 0:
            return jsonify({"error": "Book not found"}), 404

        return jsonify({"message": "Book deleted successfully"}), 200
    except PyMongoError:
        app.logger.exception("Failed to delete book")
        return jsonify({"error": "Database operation failed"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
