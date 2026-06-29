# Incident Response Runbook

## Purpose

This runbook provides standardized procedures for identifying, investigating, mitigating, and recovering from incidents affecting the AI chatbot deployed on Kubernetes.

---

## Severity Levels

| Severity | Description                   | Response Time |
| -------- | ----------------------------- | ------------- |
| P0       | Complete service outage       | Immediate     |
| P1       | Critical latency (>2 seconds) | 15 Minutes    |
| P2       | Accuracy degradation (<90%)   | 30 Minutes    |
| P3       | Informational alerts          | Best Effort   |

---

# Scenario 1 – High Latency

## Symptoms

* Slow chatbot responses
* High inference latency
* Prometheus latency alert triggered

## Investigation

```bash
kubectl get pods
kubectl logs deployment/retailbot-chatbot
kubectl top pods
```

## Recovery

```bash
kubectl rollout restart deployment retailbot-chatbot
```

Verify the Grafana dashboard to confirm latency returns to normal.

---

# Scenario 2 – Model Accuracy Degradation

## Symptoms

* Model accuracy falls below 90%.
* Increase in incorrect chatbot responses.

## Investigation

* Review Prometheus metrics.
* Verify deployed model version.
* Compare current and previous model performance.

## Recovery

* Roll back to the previous stable model version.
* Restart the deployment if required.

---

# Scenario 3 – Pod Crash

## Symptoms

* CrashLoopBackOff
* Liveness probe failures

## Investigation

```bash
kubectl describe pod <pod-name>
kubectl logs <pod-name>
```

## Recovery

```bash
kubectl rollout restart deployment retailbot-chatbot
```

---

## Validation Checklist

* Pods are in Running state.
* Health endpoint returns HTTP 200.
* Metrics are visible in Prometheus.
* Grafana dashboard is updating.
* Alerts are cleared.
