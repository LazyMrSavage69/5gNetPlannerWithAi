import json
import random
import time
import math

NUM_USERS = 20
NUM_GNBS = 3
BANDWIDTH = 20e6  # 20 MHz

def generate_positions(n):
    return [[random.uniform(0, 100), random.uniform(0, 100)] for _ in range(n)]

users = generate_positions(NUM_USERS)
gnbs = generate_positions(NUM_GNBS)

def distance(u, g):
    return math.sqrt((u[0]-g[0])**2 + (u[1]-g[1])**2)

def calculate_sinr(user, gnbs):
    signals = []
    for g in gnbs:
        d = distance(user, g) + 1e-3
        signals.append(1 / (d**2))

    best_signal = max(signals)
    interference = sum(signals) - best_signal
    noise = 1e-9

    return best_signal / (interference + noise)

def shannon_capacity(sinr):
    return BANDWIDTH * math.log2(1 + sinr) / 1e6  # Mbps

def latency_model(sinr, load):
    base_latency = 10  # ms
    sinr_factor = 1 / (sinr + 0.1)
    load_factor = 1 + load
    return base_latency * sinr_factor * load_factor

def predict_next_sinr(current):
    # Simple AI-like prediction (trend + noise)
    return current + random.uniform(-0.2, 0.2)

def assign_gnb(user):
    distances = [distance(user, g) for g in gnbs]
    return distances.index(min(distances))

print("🚀 AI + KPI Digital Twin Running...")

while True:
    data = {
        "users": [],
        "gnbs": gnbs,
        "connections": [],
        "kpis": {}
    }

    cell_load = [0] * NUM_GNBS

    # Assign users
    assignments = []
    for user in users:
        gnb_id = assign_gnb(user)
        assignments.append(gnb_id)
        cell_load[gnb_id] += 1

    # Normalize load
    cell_load = [l / NUM_USERS for l in cell_load]

    total_throughput = 0
    total_latency = 0

    for i, user in enumerate(users):
        user[0] += random.uniform(-2, 2)
        user[1] += random.uniform(-2, 2)

        sinr = calculate_sinr(user, gnbs)
        gnb_id = assignments[i]

        throughput = shannon_capacity(sinr)
        latency = latency_model(sinr, cell_load[gnb_id])
        predicted = predict_next_sinr(sinr)

        total_throughput += throughput
        total_latency += latency

        data["users"].append({
            "id": i,
            "x": user[0],
            "y": user[1],
            "sinr": sinr,
            "throughput": throughput,
            "latency": latency,
            "predicted_sinr": predicted
        })

        data["connections"].append({
            "user": i,
            "gnb": gnb_id
        })

    data["kpis"] = {
        "avg_throughput": total_throughput / NUM_USERS,
        "avg_latency": total_latency / NUM_USERS,
        "cell_load": cell_load
    }

    with open("live_data.json", "w") as f:
        json.dump(data, f)

    print(f"Throughput: {data['kpis']['avg_throughput']:.2f} Mbps | Latency: {data['kpis']['avg_latency']:.2f} ms")

    time.sleep(1)