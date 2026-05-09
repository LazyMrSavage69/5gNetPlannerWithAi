import numpy as np
from src.entities import BaseStation, User
from src.environment import move_users
from src.metrics import compute_sinr
from config import *

class NetworkSimulation:
    def __init__(self):
        self.base_stations = []
        self.users = []

    def initialize(self):
        # Create base stations
        for i in range(NUM_BASE_STATIONS):
            pos = np.random.uniform(0, AREA_SIZE, size=2)
            self.base_stations.append(BaseStation(i, pos))

        # Create users
        for i in range(NUM_USERS):
            pos = np.random.uniform(0, AREA_SIZE, size=2)
            self.users.append(User(i, pos))

        self._associate_users()

    def _associate_users(self):
        for user in self.users:
            closest_bs = min(
                self.base_stations,
                key=lambda bs: np.linalg.norm(user.position - bs.position)
            )
            user.connected_bs = closest_bs

    def step(self):
        move_users(self.users)

        sinrs = []
        for user in self.users:
            debug = (user.id == 0)
            user.sinr = compute_sinr(user, self.base_stations, debug=debug)
            sinrs.append(user.sinr)

        return {
            "avg_sinr": np.mean(sinrs),
            "min_sinr": np.min(sinrs)
        }
