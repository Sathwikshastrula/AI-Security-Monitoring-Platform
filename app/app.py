"""
M3_chatbot_app.py - RetailBot Chatbot Service
E-commerce Customer Service AI

This is RetailBot's production chatbot that handles customer inquiries.
Currently running with NO monitoring - your task is to add observability.

CURRENT STATE:
- No metrics collection
- No health probes
- Manual scaling only
- Last outage took 4 hours to diagnose

EXPECTED TRAFFIC:
- Current: 50K conversations/day
- Black Friday: 500K conversations/day (10x)
"""

from flask import Flask, request, jsonify
import time
import random
import logging
from datetime import datetime
from typing import Dict, Any


from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)


REQUESTS_TOTAL = Counter(
    'chatbot_requests_total',
    'Total chatbot requests',
    ['endpoint', 'status']
)

INFERENCE_LATENCY = Histogram(
    'chatbot_inference_latency_seconds',
    'Time spent processing chat requests',
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)

ACTIVE_CONVERSATIONS = Gauge(
    'chatbot_active_conversations',
    'Number of currently active conversations'
)

MODEL_ACCURACY = Gauge(
    'chatbot_model_accuracy',
    'Current model accuracy estimate'
)

ERRORS_TOTAL = Counter(
    'chatbot_errors_total',
    'Total errors by type',
    ['error_type']
)

# =============================================================================
# Simulated Model and State
# =============================================================================

# Simulated model state
MODEL_STATE = {
    
    "version": "v2.1.0",
    "loaded": True,
    "accuracy": 0.92,
    "avg_latency_ms": 150,
}
MODEL_ACCURACY.set(MODEL_STATE["accuracy"])
active_conversations: Dict[str, Any] = {}


def simulate_inference(message: str) -> Dict[str, Any]:
    """
    Simulate AI model inference with realistic behavior.
    In production, this would call the actual model.
    """
    # Simulate processing time (varies with message length)
    base_latency = MODEL_STATE["avg_latency_ms"]
    message_factor = len(message) / 100  # Longer messages take more time
    latency_ms = base_latency * (1 + message_factor) + random.gauss(0, 20)
    latency_ms = max(50, min(latency_ms, 2000))  # Clamp between 50ms and 2s
    
    time.sleep(latency_ms / 1000)
    
    # Simulate response
    responses = [
        "I'd be happy to help you with that!",
        "Let me look that up for you.",
        "Your order is on its way!",
        "I can assist with returns and exchanges.",
        "Would you like me to connect you with a specialist?",
    ]
    
    return {
        "response": random.choice(responses),
        "confidence": 0.7 + random.random() * 0.25,
        "latency_ms": latency_ms,
        "model_version": MODEL_STATE["version"],
    }


def simulate_model_load_check() -> bool:
    """Check if model is loaded and ready."""
    # Simulate occasional slow startup
    return MODEL_STATE["loaded"]


def simulate_warmup() -> bool:
    """Simulate model warmup for readiness probe."""
    # Model needs a few inference calls to be "warm"
    return len(active_conversations) > 0 or MODEL_STATE["loaded"]


# =============================================================================
# API Endpoints
# =============================================================================

@app.route("/health", methods=["GET"])
def health():
    """
    Basic health check endpoint.
    
    TODO: This should be used by Kubernetes livenessProbe
    - Should return 200 if the service is alive
    - Should return 500 if the service should be restarted
    """
   
    REQUESTS_TOTAL.labels(
        endpoint="/health",
        status="success"
    ).inc()
    
    
    if not MODEL_STATE["loaded"]:
        return jsonify({"status": "unhealthy", "reason": "model not loaded"}), 500
    
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "model_version": MODEL_STATE["version"],
    })


@app.route("/ready", methods=["GET"])
def ready():
    """
    Readiness check endpoint.
    
    TODO: This should be used by Kubernetes readinessProbe
    - Should return 200 if ready to receive traffic
    - Should return 503 if not ready (model warming up, etc.)
    """
    if not simulate_model_load_check():
        return jsonify({"status": "not_ready", "reason": "model loading"}), 503
    
    if not simulate_warmup():
        return jsonify({"status": "not_ready", "reason": "warming up"}), 503
    REQUESTS_TOTAL.labels(
        endpoint="/ready",
        status="success"
    ).inc()
    
    return jsonify({
        "status": "ready",
        "active_conversations": len(active_conversations),
    })


@app.route("/chat", methods=["POST"])
def chat():
    """
    Main chat endpoint - processes customer messages.
    
    TODO: Add comprehensive metrics tracking:
    - Request counter (success/failure)
    - Latency histogram
    - Active conversations gauge
    """
    start_time = time.time()
    
    try:
        data = request.get_json()
        if not data or "message" not in data:
            ERRORS_TOTAL.labels(error_type='invalid_request').inc()
            return jsonify({"error": "Message required"}), 400
        
        conversation_id = data.get("conversation_id", f"conv-{int(time.time())}")
        message = data["message"]
        
        # Track active conversation
        active_conversations[conversation_id] = {
            "started": datetime.now().isoformat(),
            "messages": active_conversations.get(conversation_id, {}).get("messages", 0) + 1,
        }
        

        ACTIVE_CONVERSATIONS.set(len(active_conversations))
        
        # Simulate random failures (for testing error handling)
        if random.random() < 0.02:  # 2% error rate
            ERRORS_TOTAL.labels(error_type='inference_failure').inc()
            raise Exception("Simulated inference failure")
        
        # Process message
        result = simulate_inference(message)
        
        # Calculate total latency
        total_latency = time.time() - start_time
        
        INFERENCE_LATENCY.observe(total_latency)
        REQUESTS_TOTAL.labels(endpoint='/chat', status='success').inc()
        
        return jsonify({
            "conversation_id": conversation_id,
            **result,
            "total_latency_ms": total_latency * 1000,
        })
        
    except Exception as e:
        logger.error(f"Chat error: {e}")
        REQUESTS_TOTAL.labels(endpoint='/chat', status='error').inc()
        return jsonify({"error": str(e)}), 500


@app.route("/conversation/<conversation_id>/end", methods=["POST"])
def end_conversation(conversation_id: str):
    """End a conversation and clean up resources."""
    if conversation_id in active_conversations:
        del active_conversations[conversation_id]
        ACTIVE_CONVERSATIONS.set(len(active_conversations))
    
    return jsonify({"status": "ended", "conversation_id": conversation_id})


@app.route("/metrics", methods=["GET"])
def metrics():
    """
    Prometheus metrics endpoint.
    
    """

    
   
    return (
        generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}
    )


@app.route("/simulate/load", methods=["POST"])
def simulate_load():
    """Simulate high load for testing (for lab exercises)."""
    data = request.get_json() or {}
    num_requests = data.get("requests", 100)
    
    results = {"success": 0, "errors": 0, "total_latency_ms": 0}
    
    for _ in range(num_requests):
        try:
            result = simulate_inference("Test message for load simulation")
            results["success"] += 1
            results["total_latency_ms"] += result["latency_ms"]
        except Exception:
            results["errors"] += 1
    
    results["avg_latency_ms"] = results["total_latency_ms"] / max(results["success"], 1)
    
    return jsonify(results)


@app.route("/simulate/degrade", methods=["POST"])
def simulate_degradation():
    """Simulate model degradation for testing rollback (for lab exercises)."""
    data = request.get_json() or {}
    
    MODEL_STATE["accuracy"] = data.get("accuracy", 0.70)
    MODEL_ACCURACY.set(MODEL_STATE["accuracy"])
    MODEL_STATE["avg_latency_ms"] = data.get("latency_ms", 500)
    
    return jsonify({
        "status": "degraded",
        "new_accuracy": MODEL_STATE["accuracy"],
        "new_latency_ms": MODEL_STATE["avg_latency_ms"],
    })


@app.route("/simulate/recover", methods=["POST"])
def simulate_recovery():
    """Recover from simulated degradation."""
    MODEL_STATE["accuracy"] = 0.92
    MODEL_ACCURACY.set(MODEL_STATE["accuracy"])
    MODEL_STATE["avg_latency_ms"] = 150
   
    
    return jsonify({"status": "recovered", "model_state": MODEL_STATE})


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("Starting RetailBot Chatbot Service")
    logger.info("=" * 60)
    logger.info(f"Model version: {MODEL_STATE['version']}")
    logger.info("WARNING: No metrics configured - complete the TODOs!")
    logger.info("=" * 60)
    app.run(host="0.0.0.0", port=8080, debug=True)
