# Script simples para testar o tempo da fila com 1 e com 4 workers no Minikube

import json
import subprocess
import time
import urllib.request


def pegar_url():
    saida = subprocess.check_output(["minikube", "service", "producer-service", "--url"], text=True)
    return saida.strip().splitlines()[0]


def chamar_api(url, rota, metodo="GET", corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    headers = {"Content-Type": "application/json"} if corpo is not None else {}

    req = urllib.request.Request(f"{url}{rota}", data=dados, headers=headers, method=metodo)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode())


def rodar_teste(url, nome, qtd=30, iteracoes=250000):
    chamar_api(url, "/reset", metodo="POST", corpo={})

    inicio = time.time()
    chamar_api(url, "/tasks", metodo="POST", corpo={
        "count": qtd,
        "iterations": iteracoes,
        "payload": nome,
    })

    while True:
        st = chamar_api(url, "/status")
        if st["total_completed"] >= qtd:
            tempo = time.time() - inicio
            print(f"\n--- {nome} ---")
            print(f"Tempo total: {tempo:.2f}s ({qtd / tempo:.2f} tarefas/s)")
            print("Divisao por pod:", st["processed_by_pod"])
            return tempo
        time.sleep(0.2)


if __name__ == "__main__":
    url = pegar_url()
    print("URL da API:", url)

    # teste 1: apenas 1 worker
    subprocess.run(["kubectl", "scale", "deployment", "worker", "--replicas=1"], check=True)
    subprocess.run(["kubectl", "rollout", "status", "deployment/worker", "--timeout=60s"], check=True)
    t1 = rodar_teste(url, "teste_1_worker")

    # teste 2: escalando para 4 workers
    subprocess.run(["kubectl", "scale", "deployment", "worker", "--replicas=4"], check=True)
    subprocess.run(["kubectl", "rollout", "status", "deployment/worker", "--timeout=60s"], check=True)
    t4 = rodar_teste(url, "teste_4_workers")

    print(f"\nGanho de velocidade (1 -> 4 workers): {t1 / t4:.2f}x")
