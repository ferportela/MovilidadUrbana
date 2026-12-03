# TC2008B. Sistemas Multiagentes y Gráficas Computacionales
# Python flask server to interact with webGL.
# Octavio Navarro. 2024

import json
import os

import requests
from flask import Flask, request, jsonify
from flask_cors import CORS, cross_origin
from traffic_base.model import CityModel
from traffic_base.agent import Bike, Obstacle

# Parameters of the model:
map_file = "2026_base.txt"
seed = 42
spawn_every = 10
cityModel = None
currentStep = 0

# Contest API. The results are sent every POST_EVERY steps, and when the model stops
# CONTEST_URL and CONTEST_ENDPOINT change where they are sent (docker-compose.yml sets them)
# The server only validates the results, post_example.py is the one that saves an attempt
url = os.environ.get("CONTEST_URL", "http://10.49.12.56:5000/api/")
endpoint = os.environ.get("CONTEST_ENDPOINT", "validate_attempt")
year = 2026
classroom = 322
team_name = "Ciudad Ciclista"
POST_EVERY = 10

# This application will be used to interact with WebGL
app = Flask("Traffic example")
cors = CORS(app, origins=['http://localhost'])

# Sends the current results of the simulation to the contest API
def postAttempt():
    data = {
        "year": year,
        "classroom": classroom,
        "name": team_name,
        "current_cars": cityModel.num_bikes(),
        "total_arrived": cityModel.arrived,
        "total_spawned": cityModel.spawned
    }
    print(f"Step {currentStep}: {data['current_cars']} on the map, {data['total_arrived']} arrived, {data['total_spawned']} spawned")
    headers = {
        "Content-Type": "application/json"
    }

    # If the contest server fails, the simulation continues
    try:
        response = requests.post(url+endpoint, data=json.dumps(data), headers=headers, timeout=1)
        print("Request " + ("successful" if response.status_code == 200 else "failed"), "Status code:", response.status_code)
        print("Response:", response.text)
    except requests.RequestException as e:
        print("Contest API error:", e)


# This route will be used to send the parameters of the simulation to the server.
# The servers expects a POST request with the parameters in a.json.
@app.route('/init', methods=['GET', 'POST'])
@cross_origin()
def initModel():
    global currentStep, cityModel, map_file, seed, spawn_every

    if request.method == 'POST':
        try:
            map_file = request.json.get('map', map_file)
            seed = int(request.json.get('seed', seed))
            spawn_every = int(request.json.get('spawnEvery', spawn_every))
            currentStep = 0

        except Exception as e:
            print(e)
            return jsonify({"message": "Error initializing the model"}), 500

    print(f"Model parameters:{map_file, seed, spawn_every}")

    # Create the model using the parameters sent by the application
    cityModel = CityModel(map_file, seed, spawn_every)

    # Return a message to saying that the model was created successfully
    return jsonify({"message": f"Parameters recieved, model initiated.\nSize: {cityModel.width}x{cityModel.height}"})


# This route will be used to get the positions of the agents
@app.route('/getAgents', methods=['GET'])
@cross_origin()
def getAgents():
    global cityModel

    if request.method == 'GET':
        # Get the positions of the agents and return them to WebGL in JSON.json.t.
        # Note that the positions are sent as a list of dictionaries, where each dictionary has the id and position of an agent.
        # The y coordinate is set to 1, since the agents are in a 3D world. The z coordinate corresponds to the row (y coordinate) of the grid in mesa.
        try:
            agentCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Bike) for obj in cell.agents)
            ).cells
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in agentCells
                for agent in cell.agents
                if isinstance(agent, Bike)
            ]
            # print(f"AGENTS: {agents}")

            agentPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y":1, "z":coordinate[1]}
                for (coordinate, a) in agents
            ]
            # print(f"AGENT POSITIONS: {agentPositions}")

            return jsonify({'positions': agentPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with the agent positions"}), 500

# This route will be used to get the positions of the obstacles
@app.route('/getObstacles', methods=['GET'])
@cross_origin()
def getObstacles():
    global cityModel

    if request.method == 'GET':
        try:
            # Get the positions of the obstacles and return them to WebGL in JSON.json.t.
            # Same as before, the positions are sent as a list of dictionaries, where each dictionary has the id and position of an obstacle.

            obstacleCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Obstacle) for obj in cell.agents)
            )
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in obstacleCells
                for agent in cell.agents
                if isinstance(agent, Obstacle)
            ]
            # print(f"AGENTS: {agents}")

            obstaclePositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y":1, "z":coordinate[1]}
                for (coordinate, a) in agents
            ]
            # print(f"OBSTACLE POSITIONS: {obstaclePositions}")

            return jsonify({'positions': obstaclePositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with obstacle positions"}), 500

# This route will be used to get the state of the traffic lights: "green", "amber" or "red"
@app.route('/getTrafficLights', methods=['GET'])
@cross_origin()
def getTrafficLights():
    global cityModel

    if request.method == 'GET':
        try:
            lightPositions = [
                {"id": str(l.unique_id), "x": l.cell.coordinate[0], "z": l.cell.coordinate[1],
                 "state": l.display_state()}
                for l in cityModel.traffic_lights
            ]

            return jsonify({'positions': lightPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with the traffic lights"}), 500

# This route will be used to update the model
@app.route('/update', methods=['GET'])
@cross_origin()
def updateModel():
    global currentStep, cityModel
    if request.method == 'GET':
        try:
        # Update the model and return a message to WebGL saying that the model was updated successfully
        # Once no more bikes can be added, the model stops and running is False
            if cityModel.running:
                cityModel.step()
                currentStep += 1
                if currentStep % POST_EVERY == 0 or not cityModel.running:
                    postAttempt()
            return jsonify({'message': f'Model updated to step {currentStep}.', 'currentStep':currentStep,
                            'running': cityModel.running})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error during step."}), 500


if __name__=='__main__':
    # Run the flask server in port 8585
    # app.run(host="localhost", port=8585, debug=True)
    # Bind 0.0.0.0 in Docker so the port is reachable from other containers and the host.
    host = os.environ.get("FLASK_HOST", "localhost")
    port = int(os.environ.get("FLASK_PORT", "8585"))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() in ("1", "true", "yes")
    app.run(host=host, port=port, debug=debug)
