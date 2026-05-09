import numpy as np
from config import AREA_SIZE

def update_user_positions(users, dt):
    for user in users:
        user.position += user.velocity * dt

        # boundary check (bounce)
        for i in range(2):
            if user.position[i] < 0 or user.position[i] > AREA_SIZE:
                user.velocity[i] *= -1
