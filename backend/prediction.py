# Mock prediction for now. We will add Scikit-learn Random Forest later.
def predict_demand(scenario: str):
    if scenario == "peak":
        return 45
    elif scenario == "rainfall":
        return 30
    return 20