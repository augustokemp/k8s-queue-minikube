import json
import os
import socket
import time
import uuid
from flask import Flask, jsonify, request
import redis

app = Flask(__name__)

# pega as configs das variaveis de ambiente (vem do configmap do k8s)
REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
FILA = os.getenv("QUEUE_NAME", "tasks_queue")

pod = socket.gethostname()

r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


@app.route("/health", methods=["GET"])
def health():
    # checagem simples pra saber se a api e o redis estao respondendo
    try:
        r.ping()
        return jsonify({"status": "ok", "pod": pod}), 200
    except Exception as e:
        return jsonify({"status": "erro", "detalhe": str(e)}), 503


@app.route("/", methods=["GET"])
@app.route("/status", methods=["GET"])
def status():
    # mostra quantas tarefas ainda estao na fila e quantas cada worker fez
    na_fila = r.llen(FILA)
    enviadas = int(r.get("stats:submitted") or 0)
    concluidas = int(r.get("stats:completed") or 0)

    por_pod = {}
    for k, v in r.hgetall("stats:by_pod").items():
        por_pod[k] = int(v)

    return jsonify({
        "producer_pod": pod,
        "queue_name": FILA,
        "queue_length": na_fila,
        "total_submitted": enviadas,
        "total_completed": concluidas,
        "processed_by_pod": por_pod,
    }), 200


@app.route("/tasks", methods=["POST"])
def criar_tarefas():
    """Recebe o pedido e joga as tarefas na fila do Redis sem travar o usuario."""
    dados = request.get_json(silent=True) or {}
    texto = str(dados.get("payload", "tarefa-teste"))
    iteracoes = int(dados.get("iterations", 200000))
    qtd = int(dados.get("count", 1))

    ids = []
    pipe = r.pipeline()

    for i in range(qtd):
        task_id = str(uuid.uuid4())[:8]
        tarefa = {
            "id": task_id,
            "payload": f"{texto}-{i + 1}" if qtd > 1 else texto,
            "iterations": iteracoes,
            "created_at": time.time(),
        }
        pipe.rpush(FILA, json.dumps(tarefa))
        ids.append(task_id)

    pipe.incrby("stats:submitted", qtd)
    pipe.execute()

    return jsonify({
        "enqueued": qtd,
        "producer_pod": pod,
        "task_ids": ids[:10],
    }), 202


@app.route("/reset", methods=["POST"])
def resetar():
    # limpa a fila e os contadores pra fazer um teste novo do zero
    r.delete(FILA, "stats:submitted", "stats:completed", "stats:by_pod")
    return jsonify({"reset": True, "pod": pod}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
