/*
 * Functions to connect to an external API to get the coordinates of agents
 *
 * Gilberto Echeverria
 * 2026-09-04
 *
 * Adapted for the bike city: the functions return the data to the scene, and
 * there is one more route for the state of the traffic lights.
 */


'use strict';

// Position of a bike, and state of a traffic light, as sent by the server
export interface AgentPos { id: string; x: number; z: number; }
export interface LightState { id: string; x: number; z: number; state: 'green' | 'amber' | 'red'; }

// Define the agent server URI
const agent_server_uri = "http://localhost:8585/";

// Define the data object to send to the server.
// ?spawnEvery=N in the URL changes every how many steps bikes are added
// (e.g. 1 fills the city until the simulation stops)
export const initData = {
    spawnEvery: Number(new URLSearchParams(location.search).get('spawnEvery')) || 10,
};


/* FUNCTIONS FOR THE INTERACTION WITH THE MESA SERVER */

/*
 * Initializes the agents model by sending a POST request to the agent server.
 */
export async function initAgentsModel() {
    try {
        // Send a POST request to the agent server to initialize the model
        let response = await fetch(agent_server_uri + "init", {
            method: 'POST',
            headers: { 'Content-Type':'application/json' },
            body: JSON.stringify(initData)
        });

        // Check if the response was successful
        if (response.ok) {
            // Parse the response as JSON and log the message
            let result = await response.json();
            console.log(result.message);
        }

    } catch (error) {
        // Log any errors that occur during the request
        console.log(error);
    }
}

/*
 * Updates the model by sending a request to the agent server.
 * Returns false once the model stopped (no more bikes can be added).
 */
export async function update(): Promise<boolean> {
    // Send a request to the agent server to update the model
    let response = await fetch(agent_server_uri + "update");
    let result = await response.json();
    return result.running;
}

/*
 * Retrieves the current positions of all agents (bikes) from the agent server.
 */
export async function getAgents(): Promise<AgentPos[]> {
    // Send a GET request to the agent server to retrieve the agent positions
    let response = await fetch(agent_server_uri + "getAgents");
    let result = await response.json();
    // The server sends y=1; the bikes are drawn on the ground, so only x and z are used
    return result.positions.map((agent: any) => ({ id: agent.id, x: agent.x, z: agent.z }));
}

/*
 * Retrieves the state ("green", "amber" or "red") of all traffic lights from the agent server.
 */
export async function getTrafficLights(): Promise<LightState[]> {
    // Send a GET request to the agent server to retrieve the traffic lights
    let response = await fetch(agent_server_uri + "getTrafficLights");
    let result = await response.json();
    return result.positions;
}
