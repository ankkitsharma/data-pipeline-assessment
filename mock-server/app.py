import json
import os
from flask import Flask, jsonify, request, abort

app = Flask(__name__)

DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "customers.json")

customers = []


def load_customers():
    global customers
    with open(DATA_FILE, "r") as f:
        customers = json.load(f)
    print(f"Loaded {len(customers)} customers from {DATA_FILE}")


@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify(
        {
            "status": "healthy",
            "service": "mock-server",
            "total_customers": len(customers),
        }
    ), 200


@app.route("/api/customers", methods=["GET"])
def get_customers():
    try:
        page = int(request.args.get("page", 1))
        limit = int(request.args.get("limit", 10))
    except ValueError:
        return jsonify({"error": "page and limit must be integers"}), 400

    if page < 1:
        return jsonify({"error": "page must be >= 1"}), 400
    if limit < 1 or limit > 100:
        return jsonify({"error": "limit must be between 1 and 100"}), 400

    total = len(customers)
    start = (page - 1) * limit
    end = start + limit
    page_data = customers[start:end]

    return jsonify(
        {"data": page_data, "total": total, "page": page, "limit": limit}
    ), 200


@app.route("/api/customers/<customer_id>", methods=["GET"])
def get_customer(customer_id):
    customer = next((c for c in customers if c["customer_id"] == customer_id), None)
    if customer is None:
        return jsonify({"error": f"Customer '{customer_id}' not found"}), 404
    return jsonify(customer), 200


if __name__ == "__main__":
    load_customers()
    app.run(host="0.0.0.0", port=5000, debug=False)


# Load customers when the module is imported (for gunicorn)
load_customers()
