import numpy as np
from config import FREQUENCY, NOISE_POWER

def path_loss(distance):
    if distance < 1:
        distance = 1

    frequency_mhz = FREQUENCY / 1e6
    return 32.4 + 20*np.log10(frequency_mhz) + 20*np.log10(distance)


def rayleigh_fading():
    return np.random.rayleigh(scale=1.0)


def compute_sinr(user, base_stations, debug=False):
    signal = 0
    interference = 0

    for bs in base_stations:
        dist = np.linalg.norm(user.position - bs.position)
        pl = path_loss(dist)

        power_linear = 10 ** ((bs.power - pl) / 10)
        fading = rayleigh_fading()

        if bs == user.connected_bs:
            signal += power_linear * fading
        else:
            interference += power_linear * fading

    if debug:
        print(f"Signal: {signal:.6e}, Interference: {interference:.6e}, Noise: {NOISE_POWER:.6e}")

    sinr = signal / (interference + NOISE_POWER)
    return 10 * np.log10(sinr + 1e-9)
