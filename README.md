# Estudo de Caso — Fila de Tarefas no Kubernetes com Minikube

Projeto da disciplina de **Sistemas Distribuídos** (IFC – Campus Camboriú).
A ideia é mostrar na prática como o Kubernetes gerencia contêineres usando o **Minikube** localmente, com uma aplicação simples de produtor e consumidor em **Python (Flask)** e **Redis**.

## Como o sistema está organizado

- **Redis** (`02-redis.yaml`): guarda a fila de tarefas (`tasks_queue`) e só é acessível dentro do cluster (`ClusterIP`).
- **Producer API** (`03-producer.yaml`): API em Flask exposta via `NodePort` (porta `30080`) com rotas `/health`, `/tasks`, `/status` e `/reset`.
- **Worker** (`04-worker.yaml`): lê as tarefas da fila usando `BLPOP` e simula trabalho de CPU calculando hashes SHA-256.
- **ConfigMap** (`01-configmap.yaml`): passa o endereço do Redis e o nome da fila para os Pods.

## Passo a passo para rodar

1. Iniciar o cluster local no Minikube:
```bash
minikube start --driver=docker
```

2. Gerar a imagem da aplicação dentro do Minikube:
```bash
minikube image build -t k8s-fila-app:1.0 ./app
```

3. Subir os recursos no cluster:
```bash
kubectl apply -f k8s/01-configmap.yaml
kubectl apply -f k8s/02-redis.yaml
kubectl apply -f k8s/03-producer.yaml
kubectl apply -f k8s/04-worker.yaml
```

4. Conferir se os Pods e Services subiram:
```bash
kubectl get pods
kubectl get services
```

5. Pegar a URL da API e enviar algumas tarefas de teste:
```bash
URL=$(minikube service producer-service --url)
curl -X POST "$URL/tasks" -H "Content-Type: application/json" -d '{"count": 20, "iterations": 200000}'
curl "$URL/status"
```

6. Testar escalonamento e recuperação de falhas:
```bash
# aumentar para 3 workers
kubectl scale deployment worker --replicas=3
kubectl get pods

# apagar um pod para ver o Deployment recriar outro sozinho
kubectl delete pod <nome-do-pod-worker>
kubectl get pods
```

7. Quando terminar, limpar e parar o Minikube:
```bash
kubectl delete -f k8s/ --ignore-not-found
minikube stop
```
