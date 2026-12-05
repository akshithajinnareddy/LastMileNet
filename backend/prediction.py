def predict_demand(scenario: str):
    if scenario == "peak":
        return 45
    elif scenario == "rainfall":
        return 30
    return 20