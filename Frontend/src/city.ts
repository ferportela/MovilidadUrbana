/*
 * Reads the challenge map (same format as trafficBase in Mesa) and decides
 * which model goes in each cell.
 *
 * Coordinates: same as the course server.
 *   - column c of the file  -> world x (Mesa x)
 *   - row r of the file     -> z = height - r - 1  (Mesa y)
 * This way the {x, z} positions sent by the server fall in the center of the cell.
 */

'use strict';

export type Dir = [number, number];   // [dx, dz]
export type Kind = 'road' | 'light' | 'obstacle' | 'destination';

export interface Cell {
    x: number;
    z: number;
    ch: string;
    kind: Kind;
    dir?: Dir;          // roads and traffic lights
    lightPeriod?: number;
    lightStartsGreen?: boolean;
}

export interface Placement {
    model: string;
    x: number;
    z: number;
    rotY: number;       // radians
}

const DIRS: Record<string, Dir> = {
    Right: [1, 0], Left: [-1, 0], Up: [0, 1], Down: [0, -1],
};

export class CityMap {
    width: number;
    height: number;
    private cells: (Cell | undefined)[][];   // [x][z]

    constructor(text: string, dictionary: Record<string, string | number>) {
        // Same as Mesa, but without counting the '\n' as a column
        const lines = text.split('\n').filter(l => l.length > 0);
        this.height = lines.length;
        this.width = lines[0].length;
        this.cells = Array.from({ length: this.width }, () => new Array(this.height));

        lines.forEach((row, r) => {
            [...row].forEach((ch, c) => {
                const x = c;
                const z = this.height - r - 1;
                const value = dictionary[ch];
                let cell: Cell | undefined;
                if (ch === '#') {
                    cell = { x, z, ch, kind: 'obstacle' };
                } else if (ch === 'D') {
                    cell = { x, z, ch, kind: 'destination' };
                } else if (ch === 'S' || ch === 's') {
                    // In trafficBase: 'S' starts red, 's' green; the value is timeToChange
                    cell = { x, z, ch, kind: 'light', lightPeriod: Number(value),
                             lightStartsGreen: ch === 's' };
                } else if (typeof value === 'string' && DIRS[value]) {
                    cell = { x, z, ch, kind: 'road', dir: DIRS[value] };
                }
                this.cells[x][z] = cell;
            });
        });
        this.inferLightDirections();
    }

    get(x: number, z: number): Cell | undefined {
        if (x < 0 || z < 0 || x >= this.width || z >= this.height) return undefined;
        return this.cells[x][z];
    }

    all(): Cell[] {
        return this.cells.flat().filter((c): c is Cell => c !== undefined);
    }

    isDrivable(cell?: Cell): boolean {
        return cell !== undefined && (cell.kind === 'road' || cell.kind === 'light');
    }

    /*
     * The map does not say the direction of the road under a traffic light:
     * it is taken from the road that goes into or out of that cell.
     */
    private inferLightDirections(): void {
        const lights = this.all().filter(c => c.kind === 'light');
        for (let pass = 0; pass < 4; pass++) {
            for (const l of lights) {
                if (l.dir) continue;
                for (const d of Object.values(DIRS)) {
                    const before = this.get(l.x - d[0], l.z - d[1]);
                    const after = this.get(l.x + d[0], l.z + d[1]);
                    if ((before?.dir && same(before.dir, d)) || (after?.dir && same(after.dir, d))) {
                        l.dir = d;
                        break;
                    }
                }
            }
        }
        for (const l of lights) l.dir ??= [1, 0];
    }
}

export function same(a: Dir, b: Dir): boolean {
    return a[0] === b[0] && a[1] === b[1];
}

export function opposite(a: Dir, b: Dir): boolean {
    return a[0] === -b[0] && a[1] === -b[1];
}

// Angle for M4.rotationY so the +X of the model points to d
export function headingX(d: Dir): number {
    return Math.atan2(-d[1], d[0]);
}

// Angle for M4.rotationY so the +Z of the model (front of the houses) points to d
export function headingZ(d: Dir): number {
    return Math.atan2(d[0], d[1]);
}

// Stable pseudo-random per cell, so the city is always the same
function hash(x: number, z: number, salt = 0): number {
    let h = (x * 374761393 + z * 668265263 + salt * 2147483647) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

const HOUSES = ['house_step', 'house_bell', 'house_neck', 'house_cornice', 'house_small'];
const NEIGHBORS: Dir[] = [[0, 1], [0, -1], [1, 0], [-1, 0]];

export interface CityLayout {
    statics: Placement[];
    lights: { cell: Cell; placement: Placement }[];
}

export function buildCity(map: CityMap): CityLayout {
    const statics: Placement[] = [];
    const lights: { cell: Cell; placement: Placement }[] = [];
    const put = (model: string, x: number, z: number, rotY = 0) =>
        statics.push({ model, x, z, rotY });

    // Obstacle cells without a road next to them: inner courtyards
    const facesRoad = (c: Cell) => NEIGHBORS.find(d => {
        const n = map.get(c.x + d[0], c.z + d[1]);
        return map.isDrivable(n);
    });
    const interior = (x: number, z: number) => {
        const c = map.get(x, z);
        return c?.kind === 'obstacle' && !facesRoad(c);
    };
    const runLength = (c: Cell, d: Dir) => {
        let n = 1;
        for (const s of [1, -1]) {
            let k = 1;
            while (interior(c.x + d[0] * k * s, c.z + d[1] * k * s)) { n++; k++; }
        }
        return n;
    };

    for (const c of map.all()) {
        if (c.kind === 'road' || c.kind === 'light') {
            put('tile_fietspad_plain', c.x, c.z);
            roadMarkings(map, c, put);
            if (c.kind === 'light') {
                const d = c.dir!;
                // pole on the side that is not a road, at the entrance of the cell
                const right: Dir = [-d[1], d[0]];
                const left: Dir = [d[1], -d[0]];
                const outer = map.isDrivable(map.get(c.x + right[0], c.z + right[1])) ? left : right;
                const off = map.isDrivable(map.get(c.x + outer[0], c.z + outer[1])) ? 0.3 : 0.44;
                lights.push({
                    cell: c,
                    placement: {
                        model: 'traffic_light_red',
                        x: c.x - d[0] * 0.38 + outer[0] * off,
                        z: c.z - d[1] * 0.38 + outer[1] * off,
                        rotY: headingZ([-d[0], -d[1]]),
                    },
                });
            }
        } else if (c.kind === 'destination') {
            put('tile_sidewalk', c.x, c.z);
            const d = facesRoad(c);
            put('bike_rack', c.x, c.z, headingZ(d) + Math.PI / 2);
        } else {
            const d = facesRoad(c);
            if (d) {
                put('tile_sidewalk', c.x, c.z);
                const house = HOUSES[Math.floor(hash(c.x, c.z) * HOUSES.length)];
                put(house, c.x, c.z, headingZ(d));
            } else if (runLength(c, [1, 0]) >= 5 || runLength(c, [0, 1]) >= 5) {
                put('tile_water', c.x, c.z);          // gracht (canal) between the houses
            } else {
                put('tile_grass', c.x, c.z);
                const r = hash(c.x, c.z, 7);
                if (r < 0.7) {
                    put('tree', c.x + (hash(c.x, c.z, 1) - 0.5) * 0.4, c.z + (hash(c.x, c.z, 2) - 0.5) * 0.4,
                        hash(c.x, c.z, 3) * Math.PI * 2);
                } else if (r < 0.85) {
                    put('tulip_planter', c.x, c.z, hash(c.x, c.z, 4) * Math.PI);
                }
            }
        }
    }

    return { statics, lights };
}

type Put = (model: string, x: number, z: number, rotY?: number) => void;

/*
 * Painted lines: solid edge where the road ends, dashed between lanes in the
 * same direction, solid between opposite directions, arrows on straight
 * segments and a stop line before each traffic light.
 */
function roadMarkings(map: CityMap, c: Cell, put: Put): void {
    const d = c.dir!;
    const along = headingX(d);
    for (const q of [[-d[1], d[0]], [d[1], -d[0]]] as Dir[]) {
        const n = map.get(c.x + q[0], c.z + q[1]);
        const positiveSide = q[0] > 0 || q[1] > 0;   // the shared line is drawn once
        if (!map.isDrivable(n)) {
            put('marking_line', c.x + q[0] * 0.44, c.z + q[1] * 0.44, along);
        } else if (positiveSide && n!.dir && same(n!.dir, d)) {
            put('marking_dash', c.x + q[0] * 0.5, c.z + q[1] * 0.5, along);
        } else if (positiveSide && n!.dir && opposite(n!.dir, d)) {
            put('marking_line', c.x + q[0] * 0.47, c.z + q[1] * 0.47, along);
            put('marking_line', c.x + q[0] * 0.53, c.z + q[1] * 0.53, along);
        }
    }
    if (c.kind === 'light') {
        put('marking_stop', c.x - d[0] * 0.45, c.z - d[1] * 0.45, along);
        return;
    }
    const prev = map.get(c.x - d[0], c.z - d[1]);
    const next = map.get(c.x + d[0], c.z + d[1]);
    const t = d[0] !== 0 ? c.x : c.z;
    if (t % 6 === 3 && prev?.kind === 'road' && next?.kind === 'road' &&
        same(prev.dir!, d) && same(next.dir!, d)) {
        put('marking_arrow', c.x, c.z, along);
    }
}
