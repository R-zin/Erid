# Erid on Kubernetes

```bash
kubectl create namespace erid
kubectl -n erid create secret generic erid-secrets --from-env-file=erid-secrets.env
kubectl apply -k deploy/k8s/base
```

- `base/`: API and dashboard Deployments with HorizontalPodAutoscalers (API 2–8 pods), PodDisruptionBudgets, probes, Ingress, NetworkPolicies and a namespace enforcing the restricted Pod Security Standard.
- `optional/`: a migrate Job, an HPA on custom metrics (in-flight requests and WebSockets), a ServiceMonitor, and a template for the Secret.

**The full guide is in the documentation: [Kubernetes (autoscaling)](../../docs/deploy/kubernetes.md).** It covers what you need, the three-step deploy, how scaling behaves, database connection budgets and PgBouncer, and monitoring.
