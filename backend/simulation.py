SCENARIOS = {
    "normal":   {"traffic_multiplier": 1.0, "demand_multiplier": 1.0, "max_shuttles": 3},
    "peak":     {"traffic_multiplier": 1.3, "demand_multiplier": 1.5, "max_shuttles": 4},
    "rainfall": {"traffic_multiplier": 1.6, "demand_multiplier": 1.2, "max_shuttles": 2},
}

def get_scenario(name: str) -> dict:
    return SCENARIOS.get(name, SCENARIOS["normal"])