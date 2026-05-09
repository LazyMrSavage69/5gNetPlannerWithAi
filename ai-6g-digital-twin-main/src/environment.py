import numpy as np
from config import AREA_SIZE


def move_users(users):
    for user in users:
        displacement = np.random.uniform(-5, 5, size=2)
        user.position += displacement
        user.position = np.clip(user.position, 0, AREA_SIZE)
