from flask import Flask, send_from_directory, jsonify
from flask_cors import CORS
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__, static_folder="../frontend/dist", static_url_path="/")

# Enable CORS for all routes
CORS(app, origins=["http://localhost:5174", "http://localhost:3000"])

# Configuration
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
app.config['DEBUG'] = os.getenv('DEBUG', 'True').lower() == 'true'

# Serve React frontend
@app.route("/")
def serve_react_app():
    try:
        return send_from_directory(app.static_folder, "index.html")
    except FileNotFoundError:
        return jsonify({"error": "Frontend build not found. Please run 'npm run build' in the frontend directory."}), 404

# Catch-all route for React Router
@app.route("/<path:path>")
def serve_react_routes(path):
    try:
        # Try to serve the requested file
        return send_from_directory(app.static_folder, path)
    except FileNotFoundError:
        # If file not found, serve index.html (for React Router)
        return send_from_directory(app.static_folder, "index.html")

# API Routes
@app.route("/api/health")
def health_check():
    return jsonify({
        "status": "healthy",
        "message": "Smart Greenhouse Flask API is running",
        "environment": os.getenv('ENVIRONMENT', 'development')
    })

@app.route("/api/data")
def get_data():
    return jsonify({
        "message": "Hello from Smart Greenhouse Flask API!",
        "data": {
            "sensors": ["temperature", "humidity", "soil_moisture"],
            "status": "active"
        }
    })

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Resource not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

if __name__ == "__main__":
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'True').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)

