import numpy as np

class BaseStation:
    def __init__(self, id, position):
        self.id = id
        self.position = np.array(position)
        self.power = 46  # dBm
        self.connected_users = []

class User:
    def __init__(self, id, position):
        self.id = id
        self.position = np.array(position)
        self.velocity = np.random.uniform(-1, 1, size=2)
        self.sinr = 0
        self.connected_bs = None
