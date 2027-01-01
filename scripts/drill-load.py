"""Mesure en processus sur la copie restaurée, avec quatre identités de démonstration."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter
from uuid import UUID

from fastapi.testclient import TestClient
from app.core.security import create_access_token
from app.main import app


def measure(client, task):
    name, uid, school, route, headers = task
    start = perf_counter()
    response = client.get("/api/v1/" + route, headers=headers)
    elapsed = perf_counter() - start
    response.raise_for_status()
    data = response.json()
    if route == "family/snapshot":
        assert data["account"] == uid and data["children"]
        assert {c["school_id"] for c in data["children"]} == {school}
    else:
        minimum = 500 if name.startswith("demo-a") else 80
        assert len({row["id"] for row in data}) >= minimum
    return elapsed


def main():
    tasks = []
    for line in Path(sys.argv[1]).read_text().splitlines():
        name, uid, school = line.split("|")
        route = "students" if name.endswith(".direction") else "family/snapshot"
        token = create_access_token(UUID(uid), UUID(school), "local", False)
        headers = {"Authorization": "Bearer " + token, "X-Access": "local"}
        tasks.append((name, uid, school, route, headers))
    assert len(tasks) == 4
    with TestClient(app) as client:
        for workers in (8, 16, 24):
            start = perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                times = sorted(pool.map(lambda task: measure(client, task), tasks * 25))
            throughput = 100 / (perf_counter() - start)
            print(f"100 lectures, {workers} fils, p95 {times[94]:.3f} s, max {times[-1]:.3f} s, {throughput:.1f} req/s")
            if workers == 8:
                assert times[-1] < 3
            elif times[-1] >= 3:
                print("Seuil de 3 secondes dépassé sous charge renforcée")

if __name__ == "__main__":
    main()
