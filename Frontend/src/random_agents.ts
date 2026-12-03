/*
 * Drawing the city and the bikes from the Python server, for the
 * Urban Mobility challenge (TC2008B).
 *
 * - The city is built from the challenge map (assets/maps), same as in Mesa.
 * - The bikes and the traffic lights come from the Flask server.
 * - Bikes and wheels are moved with transformation matrices.
 *
 * Requires running the server:
 * ciudad_bicis/Backend/agents_server.py
 *
 * Based on BaseProject/Frontend/src/random_agents.ts (Gilberto Echeverria)
 */


'use strict';

import * as twgl from 'twgl-base.js';
import GUI from 'lil-gui';
import { M4, V3, type Mat4 } from '../libs/3d-lib';
import { Scene } from '../libs/scene_multi_shader';
import { Camera3D } from '../libs/camera3d';
import { ObjLoader } from '../libs/obj_loader';
import { CityMap, buildCity, headingX, type Placement, type Cell } from './city';
// Functions for the communication with the API
import { initData, initAgentsModel, update, getAgents, getTrafficLights,
         type AgentPos, type LightState } from '../libs/api_connection';

// Define the shader code, using GLSL 3.00
import vsCityGLSL from '../assets/shaders/vs_city.glsl?raw';
import fsCityGLSL from '../assets/shaders/fs_city.glsl?raw';

// The map, the same file the Mesa server uses
import mapText from '../assets/maps/2026_base.txt?raw';
import mapDictionary from '../assets/maps/mapDictionary.json';

// The 3D models (.obj with their .mtl)
const objFiles = import.meta.glob('../assets/models/*.obj', { query: '?raw', import: 'default', eager: true }) as Record<string, string>;
const mtlFiles = import.meta.glob('../assets/models/*.mtl', { query: '?raw', import: 'default', eager: true }) as Record<string, string>;

const SKY_DAY = [0.70, 0.82, 0.92];
const SKY_NIGHT = [0.05, 0.07, 0.14];
// Height (y) of each lens in the traffic light model, and the color of its light
const LENS: Record<string, { y: number; color: [number, number, number] }> = {
    red:   { y: 0.80, color: [1.0, 0.10, 0.06] },
    amber: { y: 0.72, color: [1.0, 0.60, 0.05] },
    green: { y: 0.64, color: [0.10, 1.0, 0.30] },
};
const MAX_POINT_LIGHTS = 64;
const BIKE_MODELS = ['bike_a', 'bike_b', 'bike_c'];
const WHEEL_OFFSETS: [number, number, number][] = [[-0.21, 0.14, 0], [0.21, 0.14, 0]];
const WHEEL_RADIUS = 0.143;

interface Instance { model: string; world: Mat4; normal: Mat4; }
interface StepData { agents: AgentPos[]; lights: LightState[]; running: boolean; }
interface BikeView {
    model: string;
    from: [number, number];
    to: [number, number];
    angle: number;
    targetAngle: number;
    spin: number;
    last: [number, number];
}

/*
 * Composite matrix: translation * rotation in Y (the models are already at world scale)
 */
function compose(x: number, z: number, rotY: number): Mat4 {
    return M4.multiply(M4.translation(V3.create(x, 0, z)), M4.rotationY(rotY));
}

function instance(p: Placement): Instance {
    const world = compose(p.x, p.z, p.rotY);
    return { model: p.model, world, normal: M4.transpose(M4.inverse(world)) };
}

/*
 * The lit lenses of the traffic lights are marked with alpha 0 so the shader
 * draws them without shading (they are always visible, in sun or shadow).
 */
function markEmissive(arrays: any, mtl: string): void {
    const glow: number[][] = [];
    let current = '';
    for (const line of mtl.split('\n')) {
        const p = line.trim().split(/\s+/);
        if (p[0] === 'newmtl') current = p[1];
        if (p[0] === 'Kd' && /^lamp_.*_on$/.test(current)) {
            glow.push(p.slice(1, 4).map(Number));
        }
    }
    const col = arrays.a_color.data as number[];
    for (let i = 0; i < col.length; i += 4) {
        if (glow.some(g => Math.abs(g[0] - col[i]) + Math.abs(g[1] - col[i + 1]) + Math.abs(g[2] - col[i + 2]) < 1e-3)) {
            col[i + 3] = 0;
        }
    }
}

class APIConnectionScene extends Scene {

    // Variable for the scene settings
    settings = {
        updateDelay: 500,
        paused: false,
        sunAngle: 40,
        daylight: 0.55,          // 1 = noon, 0 = night
        lightIntensity: 2.5,     // light sources of the traffic lights
        mode: 'starting',
        bikes: 0,
        step: 0,
    };

    declare camera: Camera3D;   // the base Scene already has a camera field
    map: CityMap;
    statics: Instance[] = [];
    trafficLights: { cell: Cell; x: number; z: number; world: Mat4; normal: Mat4 }[] = [];
    lightState = new Map<string, LightState['state']>();
    bikes = new Map<string, BikeView>();
    // Time since the last step, in milliseconds
    elapsed = 0;
    updating = false;
    next: Promise<StepData> | null = null;   // next step, requested in advance

    constructor(gl: WebGL2RenderingContext) {
        super(gl, {
            city: {vs: vsCityGLSL, fs: fsCityGLSL},
        });
        this.map = new CityMap(mapText, mapDictionary as Record<string, string | number>);

        // Load the models and place the city
        this.loadModels();
        const layout = buildCity(this.map);
        this.statics = layout.statics.map(instance);
        this.trafficLights = layout.lights.map(({ cell, placement }) => ({ cell, x: cell.x, z: cell.z, ...instance(placement) }));

        // Configure the camera for this scene, looking at the center of the city
        const cx = (this.map.width - 1) / 2, cz = (this.map.height - 1) / 2;
        this.camera = new Camera3D(
            0,              // ID
            42,             // Distance to target
            0.6,            // Azimut
            0.75,           // Elevation
            [0, 0, 10],
            [cx, 0, cz]);
        // Make the camera respond to keyboard events
        this.camera.setupControls();
        this.setupMouse(gl.canvas as HTMLCanvasElement);
    }

    private loadModels(): void {
        for (const [path, objText] of Object.entries(objFiles)) {
            const name = path.split('/').pop()!.replace('.obj', '');
            const loader = new ObjLoader();
            const mtl = mtlFiles[path.replace('.obj', '.mtl')];
            loader.loadMtl(mtl);
            const arrays = loader.loadObj(objText);
            markEmissive(arrays, mtl);
            this.addObject(name, 'city', arrays as unknown as twgl.Arrays, [1, 1, 1, 1]);
        }
    }

    private setupMouse(canvas: HTMLCanvasElement): void {
        let drag: { x: number; y: number; pan: boolean } | null = null;
        canvas.addEventListener('contextmenu', e => e.preventDefault());
        canvas.addEventListener('mousedown', e => {
            drag = { x: e.clientX, y: e.clientY, pan: e.button !== 0 || e.shiftKey };
        });
        window.addEventListener('mouseup', () => { drag = null; });
        window.addEventListener('mousemove', e => {
            if (!drag) return;
            const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
            drag.x = e.clientX; drag.y = e.clientY;
            if (drag.pan) {
                // move the target over the ground plane
                const s = Math.sin(this.camera.azimuth), c = Math.cos(this.camera.azimuth);
                const k = this.camera.distance * 0.0015;
                this.camera.panOffset[0] += (-c * dx - s * dy) * k;
                this.camera.panOffset[2] += (s * dx - c * dy) * k;
            } else {
                this.camera.rotate(-dx * 0.25, dy * 0.25);
            }
        });
        canvas.addEventListener('wheel', e => {
            e.preventDefault();
            this.camera.zoom(Math.sign(e.deltaY) * 1.5);
        }, { passive: false });
    }

    // Gets one step from the server
    private async fetchStep(): Promise<StepData> {
        const running = await update();
        const agents = await getAgents();
        const lights = await getTrafficLights();
        return { agents, lights, running };
    }

    /*
     * Applies the step that was already requested and requests the next one right
     * away, so it arrives while the bikes are animated and they do not stop waiting for it.
     */
    private async pull(): Promise<void> {
        const pending = this.next ?? this.fetchStep();
        this.next = null;
        const s = await pending;
        // Once no more bikes can be added the model stops
        this.settings.mode = s.running ? 'running' : 'finished';
        if (!s.running) {
            this.settings.paused = true;
        }
        this.settings.step++;
        for (const l of s.lights) this.lightState.set(`${l.x},${l.z}`, l.state);
        this.syncBikes(s.agents);
        if (s.running) {
            this.next = this.fetchStep();
            this.next.catch(() => {});   // the error is reported when pull() waits for it
        }
    }

    /*
     * Updates the bikes with the new positions: each one animates from its
     * previous position (from) to the new one (to)
     */
    private syncBikes(agents: AgentPos[]): void {
        const seen = new Set<string>();
        for (const a of agents) {
            seen.add(a.id);
            const b = this.bikes.get(a.id);
            if (!b) {
                const dir = this.map.get(a.x, a.z).dir;
                const n = [...a.id].reduce((s, ch) => s + ch.charCodeAt(0), 0);
                const angle = headingX(dir);
                this.bikes.set(a.id, { model: BIKE_MODELS[n % BIKE_MODELS.length], from: [a.x, a.z], to: [a.x, a.z],
                                       angle, targetAngle: angle, spin: 0, last: [a.x, a.z] });
            } else {
                b.from = b.to;
                b.to = [a.x, a.z];
                const dx = b.to[0] - b.from[0], dz = b.to[1] - b.from[1];
                if (dx || dz) b.targetAngle = Math.atan2(-dz, dx);
            }
        }
        for (const id of [...this.bikes.keys()]) if (!seen.has(id)) this.bikes.delete(id);
        this.settings.bikes = this.bikes.size;
    }

    // Draws one object with its world matrix
    private draw1(model: string, world: Mat4, normal: Mat4, vp: Mat4): void {
        this.drawObject(model, {
            u_world: world,
            u_worldInverseTransform: normal,
            u_worldViewProjection: M4.multiply(vp, world),
        });
    }

    // Function to do the actual display of the scene
    async render(deltaTime: number): Promise<number> {
        const { gl } = this;
        const dt = deltaTime;
        twgl.resizeCanvasToDisplaySize(gl.canvas as HTMLCanvasElement);
        gl.viewport(0, 0, gl.canvas.width, gl.canvas.height);

        // Clear the canvas with the color of the sky
        const day = this.settings.daylight;
        const sky = SKY_DAY.map((c, i) => SKY_NIGHT[i] + (c - SKY_NIGHT[i]) * day);
        gl.clearColor(sky[0], sky[1], sky[2], 1);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

        // Tell webgl to cull faces
        gl.enable(gl.CULL_FACE);
        gl.enable(gl.DEPTH_TEST);

        // Check for camera keys and update the camera position
        this.camera.checkKeys();
        const vp = this.camera.setupViewProjection(gl);

        // Scene uniforms
        const sun = this.settings.sunAngle * Math.PI / 180;
        const scaled = (c: number[], k: number) => [...c.map(v => v * k), 1];
        const globalUniforms = {
            u_viewWorldPosition: this.camera.posArray,
            // The sun: a light far away in the direction set by sunAngle
            u_lightWorldPosition: V3.create(Math.cos(sun) * 600, Math.sin(sun) * 1000, Math.cos(sun) * 800),
            u_ambientLight: scaled([0.50, 0.54, 0.62], 0.25 + 0.75 * day),
            u_diffuseLight: scaled([0.75, 0.72, 0.65], day),
            u_specularLight: scaled([0.15, 0.15, 0.15], day),
            u_shininess: 30,
            ...this.pointLightUniforms(),
        };
        // Set the global uniforms for all the programs used
        for (const [_name, program] of this.programs) {
            gl.useProgram(program.program);
            twgl.setUniforms(program, globalUniforms);
        }

        for (const s of this.statics) this.draw1(s.model, s.world, s.normal, vp);

        for (const l of this.trafficLights) {
            const state = this.lightState.get(`${l.x},${l.z}`) ?? 'red';
            this.draw1(`traffic_light_${state}`, l.world, l.normal, vp);
        }

        this.renderBikes(vp, dt);

        // Update the scene after the elapsed duration
        if (!this.settings.paused && !this.updating) {
            this.elapsed += dt;
            if (this.elapsed >= this.settings.updateDelay) {
                // elapsed is reset once the new positions arrive: meanwhile t = 1 and
                // the bike stays in its cell instead of going back to 'from'. If the
                // step fails, the bikes stay where they are and it is tried again.
                this.updating = true;
                this.pull()
                    .then(() => { this.elapsed = 0; })
                    .catch(e => {
                        console.log(e);
                        // wait one step before trying again
                        return new Promise(resolve => setTimeout(resolve, this.settings.updateDelay));
                    })
                    .finally(() => { this.updating = false; });
            }
        }

        return 0;
    }

    /*
     * One point light source per traffic light, in front of the lit lens,
     * with the color of that lens. It lights the pole, the road and the nearby bikes.
     */
    private pointLightUniforms(): Record<string, unknown> {
        const pos = new Float32Array(MAX_POINT_LIGHTS * 3);
        const col = new Float32Array(MAX_POINT_LIGHTS * 4);
        const n = this.trafficLights.length;
        for (let i = 0; i < n; i++) {
            const l = this.trafficLights[i];
            const lens = LENS[this.lightState.get(`${l.x},${l.z}`) ?? 'red'];
            const d = l.cell.dir;
            // position of the pole = translation of its world matrix; the light points to the incoming bikes
            pos.set([l.world[12] - d[0] * 0.12, lens.y, l.world[14] - d[1] * 0.12], i * 3);
            col.set([...lens.color.map(c => c * this.settings.lightIntensity), 1], i * 4);
        }
        return {
            u_numLights: n,
            u_pointLightWorldPosition: pos,
            u_pointLightColor: col,
            // Attenuation: 1 / (constant + linear * d + quadratic * d^2), and 0 beyond u_lightRange
            u_constant: 1.0,
            u_linear: 0.0,
            u_quadratic: 6.0,
            u_lightRange: 1.8,
        };
    }

    private renderBikes(vp: Mat4, dt: number): void {
        // Fraction of the animation between the previous and the new position
        const t = Math.min(this.elapsed / this.settings.updateDelay, 1);
        for (const b of this.bikes.values()) {
            const x = b.from[0] + (b.to[0] - b.from[0]) * t;
            const z = b.from[1] + (b.to[1] - b.from[1]) * t;
            // turn smoothly towards the direction of movement
            let da = b.targetAngle - b.angle;
            da = Math.atan2(Math.sin(da), Math.cos(da));
            b.angle += da * Math.min(1, dt * 0.012);
            const moved = Math.hypot(x - b.last[0], z - b.last[1]);
            b.spin -= moved / WHEEL_RADIUS;
            b.last = [x, z];

            const world = compose(x, z, b.angle);
            const normal = M4.transpose(M4.inverse(world));
            this.draw1(b.model, world, normal, vp);
            // wheels: world of the bike * position of the axle * rotation in Z
            for (const off of WHEEL_OFFSETS) {
                let w = M4.multiply(world, M4.translation(V3.create(...off)));
                w = M4.multiply(w, M4.rotationZ(b.spin));
                this.draw1('bike_wheel', w, M4.transpose(M4.inverse(w)), vp);
            }
        }
    }

    // Setup UI controls
    setupUI() {
        const gui = new GUI();

        const simFolder = gui.addFolder('Simulation:')
        simFolder.add( this.settings, 'mode').disable().listen()
        simFolder.add( this.settings, 'step').disable().listen()
        simFolder.add( this.settings, 'bikes').disable().listen()
        // Reloads the page, so the simulation starts again with the new value
        simFolder.add( initData, 'spawnEvery', 1, 20, 1)
            .onFinishChange((n: number) => { location.search = `spawnEvery=${n}`; })

        const animFolder = gui.addFolder('Animation:')
        animFolder.add( this.settings, 'updateDelay', 100, 2000)
        animFolder.add( this.settings, 'paused').listen()

        const lightFolder = gui.addFolder('Lighting:')
        lightFolder.add( this.settings, 'sunAngle', 10, 90)
        lightFolder.add( this.settings, 'daylight', 0, 1)
        lightFolder.add( this.settings, 'lightIntensity', 0, 6)
    }
}

/*
 * Main function to initialize the WebGL context, create the scene, and set up the UI.
 */
async function main(): Promise<number> {
    const canvas = document.querySelector('canvas');
    if (!canvas) {
        throw new Error('No canvas element found in the document');
    }

    const gl = canvas.getContext('webgl2', { antialias: true });
    if (!gl) {
        throw new Error('WebGL2 is not supported by this browser');
    }

    const scene = new APIConnectionScene(gl);

    // Initialize the agents model
    await initAgentsModel();

    scene.setupUI();
    scene.draw(0);

    return 0;
}

main()
