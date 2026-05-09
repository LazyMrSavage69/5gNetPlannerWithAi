import numpy as np

def apply_actions(sim, actions):
    for action, user_id in actions:
        user = sim.users[user_id]

        if action == "handover":
            best_bs = min(
                sim.base_stations,
                key=lambda bs: np.linalg.norm(user.position - bs.position)
            )
            user.connected_bs = best_bs