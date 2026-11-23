import hashlib
import json
import os
import signal
import socket
import time
import redis

REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
FILA = os.getenv("QUEUE_NAME", "tasks_queue")

pod = socket.gethostname()
rodando = True


def parar(signum, frame):
    # espera terminar a tarefa atual quando o k8s manda encerrar o pod
    global rodando
    print(f"[{pod}] recebendo sinal de parada, encerrando...", flush=True)
    rodando = False


signal.signal(signal.SIGTERM, parar)
signal.signal(signal.SIGINT, parar)


def calcular_hash(tarefa):
    """Simula um processamento pesado de CPU calculando SHA-256 varias vezes."""
    inicio = time.time()
    dados = f"{tarefa['id']}:{tarefa['payload']}".encode("utf-8")
    iteracoes = int(tarefa.get("iterations", 200000))

    h = dados
    for _ in range(iteracoes):
        h = hashlib.sha256(h).digest()

    tempo_ms = round((time.time() - inicio) * 1000, 1)
    return h.hex()[:10], tempo_ms


def main():
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

    # aguarda o redis subir antes de comecar a puxar tarefas
    while rodando:
        try:
            r.ping()
            print(f"[{pod}] conectado no redis ({REDIS_HOST}:{REDIS_PORT})", flush=True)
            break
        except Exception as e:
            print(f"[{pod}] esperando redis... ({e})", flush=True)
            time.sleep(2)

    while rodando:
        try:
            item = r.blpop(FILA, timeout=2)
            if not item:
                continue

            tarefa = json.loads(item[1])
            prefixo, tempo_ms = calcular_hash(tarefa)

            pipe = r.pipeline()
            pipe.incr("stats:completed")
            pipe.hincrby("stats:by_pod", pod, 1)
            pipe.execute()

            print(f"[{pod}] tarefa {tarefa['id']} concluida em {tempo_ms}ms (hash={prefixo})", flush=True)

        except Exception as e:
            print(f"[{pod}] erro ao falar com o redis: {e}", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    main()
