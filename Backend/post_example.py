# Based on CompetitionSite/post_example.py, by Gilberto Echeverria
# Runs the simulation and sends one attempt to the contest: first it is validated, then it is saved

import requests
import json
import os

from traffic_base.model import CityModel

url = os.environ.get("CONTEST_URL", "http://10.49.12.56:5000/api/")
endpoints = ["validate_attempt", "attempt"]
steps = 1000

model = CityModel("2026_base.txt", 42, 10)
while model.running and model.steps < steps:
    model.step()

data = {
    "year" : 2026,
    "classroom" : 322,
    "name" : "Ciudad Ciclista",
    "current_cars": model.num_bikes(),
    "total_arrived": model.arrived
}
print("Data:", data)

headers = {
    "Content-Type": "application/json"
}

for endpoint in endpoints:
    response = requests.post(url+endpoint, data=json.dumps(data), headers=headers)

    print(endpoint, "successful" if response.status_code == 200 else "failed", "Status code:", response.status_code)
    print("Response:", response.json())

    # The attempt is only saved if it is valid
    if response.status_code != 200:
        break
