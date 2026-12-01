# Ciudad ciclista (reto Movilidad Urbana, TC2008B)

Este proyecto consiste en el desarrollo de una simulación multiagente de tráfico urbano que busca representar y analizar el comportamiento de los vehículos dentro de una ciudad, con el objetivo de explorar soluciones que ayuden a reducir la congestión vial. A través de agentes autónomos, cada vehículo se desplaza por las calles siguiendo su dirección correspondiente, respetando los semáforos, evitando obstáculos y colisiones, y buscando llegar a un destino determinado. La simulación utiliza un entorno urbano en 3D, conectado mediante Mesa y WebGL, que permite visualizar el comportamiento de los agentes y la interacción entre ellos en tiempo real. De esta manera, el proyecto busca representar de forma gráfica cómo funciona el tráfico y cómo la coordinación entre vehículos puede contribuir a una movilidad urbana más eficiente.

Simulación multiagentes de bicis en una ciudad holandesa:

- **Backend:** modelo en Mesa con un servidor Flask.
- **Frontend:** visualización en WebGL.

La ciudad se arma a partir del mapa del reto
([trafficBase](https://github.com/octavio-navarro/TC2008B/tree/main/mesaExamples/trafficBase)),
igual en Mesa y en WebGL.

```
Backend/    Mesa + Flask (puerto 8585)
Frontend/   WebGL con Vite (puerto 5173)
```

## Integrantes

- Regina Fernanda Portela Palacios - A01786698
- Santiago Aguilar Mello - A01754105

## Cómo correrla

### 1. Backend (Mesa + Flask)

Con el ambiente de conda del curso (`environment.yml` trae mesa y flask;
también hace falta `flask-cors`):

```bash
conda activate tc2008b
cd Backend
python agents_server.py
```

O con un venv:

```bash
cd Backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python agents_server.py
```

### 2. Frontend (WebGL)

```bash
cd Frontend
npm install
npm run dev
```

Abre http://localhost:5173 (con el backend corriendo; las bicis y los
semáforos vienen del servidor). En el panel, `mode` dice `running` mientras
corre y `finished` cuando el modelo se detuvo porque ya no se podían agregar
bicis.

Con bicis cada 10 steps la ciudad nunca se llena, así que la simulación no
llega a detenerse. Para ver cómo se detiene, abre
http://localhost:5173/?spawnEvery=1 (bicis cada step).

### Docker

`docker compose up --build` desde esta carpeta levanta los dos servidores
(los `Dockerfile` son los de BaseProject adaptados). Esta opción no se ha probado.

Controles:

- **Arrastrar:** girar la cámara.
- **Clic derecho o shift + arrastrar:** mover la cámara.
- **Rueda:** zoom.
- **Teclado:** flechas, WASD y +/-.
- **Panel:** `Simulation:` (mode, step, bikes), `Animation:` (updateDelay en ms
  por step, paused) y `Lighting:` (sunAngle, daylight, lightIntensity).

## Los agentes (Backend/traffic_base)

Basado en trafficBase. `Road`, `Traffic_Light`, `Obstacle` y `Destination`
son los mismos; el agente móvil es `Bike` en lugar de `Car`.

### Bike: arquitectura por capas (subsunción)

Cada step se revisan las capas en orden; la primera que aplica decide la acción:

1. **Llegada:** si llegó a su destino en el step anterior, se quita del ambiente.
2. **Semáforo:** si la siguiente celda es un semáforo en rojo o ámbar, espera.
3. **Evitar choques:** si la siguiente celda tiene otra bici, o si otra bici
   ya cruzó en este step la otra diagonal del mismo cuadro, espera. Si lleva
   `PATIENCE` (3) steps atorada, recalcula la ruta sin esa celda. Esperar en
   un semáforo en rojo no cuenta como estar atorada.
4. **Avanzar:** da un paso por su ruta.

### Movimiento y rutas

- **Carriles:** cada celda del mapa es un carril con un sentido, igual que en
  los mapas de trafficBase (casi todas las calles tienen 2 carriles del mismo
  sentido).
- **Movimientos válidos:** al frente, o en diagonal al frente (cambio de
  carril o vuelta), siguiendo el sentido de la celda donde está. El movimiento
  nunca va en contra del carril al que entra: no puede entrar en diagonal a un
  carril que va hacia el otro lado. Al destino puede entrar por cualquier lado.
- **Ruta:** Dijkstra sobre esos movimientos. Cada paso cuesta
  `1 + CONGESTION_WEIGHT × bicis en esa celda`, así que prefiere calles con
  menos tráfico aunque no sean las más cortas. Un paso en diagonal cuesta
  `DIAGONAL_COST` (2.5) en vez de 1, para que las bicis no zigzagueen entre
  carriles ni corten esquinas. Es la estrategia "tomar las
  rutas menos congestionadas" del reto.
- **Semáforos:** igual que trafficBase. Cambian cada `timeToChange` steps;
  `S` empieza en rojo y `s` en verde. El último step antes de ponerse en rojo
  se reporta como ámbar. Una bici revisa el semáforo cada vez que entra a una
  celda de semáforo, salvo que ya esté en un semáforo del mismo sentido (cruzando
  en verde). En cada step cambian primero los semáforos y luego se mueven las
  bicis, así lo que ve la bici es lo que se dibuja.

### Modelo (CityModel)

- Agrega una bici en cada esquina libre al inicio y cada 10 steps
  (`spawnEvery`). Cada bici recibe un destino al azar al que haya ruta.
- Se detiene (`running = False`) cuando, en un step de agregar bicis, no se
  pudo agregar ninguna: ninguna esquina está libre, o desde las libres no hay
  ruta a ningún destino.
- Guarda métricas (`stats()` en `CityModel`): bicis creadas, llegadas, duración
  promedio del viaje y espera promedio.

### Métricas medidas

| Escenario | Llegadas | Viaje promedio | Espera promedio |
|---|---|---|---|
| Mapa 2025, 1000 steps, bicis cada 10 steps (semilla 42) | 376 de 404 | 57.1 steps | 7.6 steps |

En esa corrida, de 722 entradas a semáforo: 0 en rojo o ámbar, 0 movimientos
en contra de un carril, 0 bicis cruzándose en diagonal, 0 bicis fuera de la
calle y 0 bicis en la misma celda. Lo mismo en los 5 mapas (2021 a 2025) con
1500 steps y dos semillas. Con bicis cada step la simulación se detiene en los
5 mapas, sin violaciones.

Efecto de evitar congestión con tráfico alto (mapa 2025, bicis cada 2 steps,
400 steps, promedio de 5 semillas; "detenida" = ya no se pudieron agregar bicis):

| Rutas | Recalcular si se atora | Llegadas | Espera promedio | Corridas detenidas |
|---|---|---|---|---|
| Más corta | no | 436 | 21.7 steps | 0 de 5 |
| Más corta | sí | 490 | 26.3 steps | 1 de 5 |
| Evitando tráfico (peso 4) | sí | 520 | 27.4 steps | 0 de 5 |

Recalcular y evitar el tráfico aumentan las llegadas (436 → 520, +19%). La
espera promedio sube porque hay más bicis circulando al mismo tiempo. Con poco
tráfico (bicis cada 10 steps) el peso casi no cambia nada, porque casi no hay
congestión.

### Matrices de los agentes (transiciones, probabilidad y adyacencia)

Las genera `Backend/matrices.py` (correr desde `Backend/` con `python matrices.py`)
a partir de una corrida del modelo. Cada `Bike` guarda en `state` qué capa de
su arquitectura decidió su último step: `avanza`, `semaforo` (espera en un
semáforo), `bloqueada` (espera por otra bici) o `llego`. Los semáforos usan su
`display_state()`: `green`, `amber` o `red`. Como en las slides (p. 34–35),
A[s, r] es la probabilidad de pasar del estado s (renglón) al r (columna), y
cada renglón suma 1.

#### Agente Bike

**Matriz de transiciones (condición para pasar de un estado a otro)**

| desde \ hacia | avanza | semaforo | bloqueada | llego |
|---|---|---|---|---|
| **avanza** | siguiente celda libre y sin semáforo en rojo/ámbar | siguiente celda es un semáforo en rojo o ámbar | siguiente celda ocupada (a los 3 steps recalcula la ruta) | siguiente celda es su destino y está libre |
| **semaforo** | siguiente celda libre y sin semáforo en rojo/ámbar | siguiente celda es un semáforo en rojo o ámbar | siguiente celda ocupada (a los 3 steps recalcula la ruta) | — |
| **bloqueada** | siguiente celda libre y sin semáforo en rojo/ámbar | — | siguiente celda ocupada (a los 3 steps recalcula la ruta) | siguiente celda es su destino y está libre |
| **llego** | — | — | — | se quita del ambiente (absorbente) |

**Matriz de probabilidad (estimada en 1000 steps, mapa 2025_base.txt, semilla 42)**

| desde \ hacia | avanza | semaforo | bloqueada | llego |
|---|---|---|---|---|
| **avanza** | 0.947 | 0.021 | 0.012 | 0.020 |
| **semaforo** | 0.146 | 0.853 | 0.001 | 0.000 |
| **bloqueada** | 0.660 | 0.000 | 0.337 | 0.003 |
| **llego** | 0.000 | 0.000 | 0.000 | 1.000 |

**Matriz de adyacencia (1 = la transición existe)**

| desde \ hacia | avanza | semaforo | bloqueada | llego |
|---|---|---|---|---|
| **avanza** | 1 | 1 | 1 | 1 |
| **semaforo** | 1 | 1 | 1 | 0 |
| **bloqueada** | 1 | 0 | 1 | 1 |
| **llego** | 0 | 0 | 0 | 1 |

Transiciones contadas: avanza 18653, semaforo 2661, bloqueada 344, llego 376

#### Agente Traffic_Light (timeToChange = 7)

**Matriz de transiciones**

| desde \ hacia | green | amber | red |
|---|---|---|---|
| **green** | no han pasado timeToChange − 1 steps | último step antes de cambiar | — |
| **amber** | — | — | pasaron timeToChange steps |
| **red** | pasaron timeToChange steps | — | no han pasado timeToChange steps |

**Matriz de probabilidad (estimada)**

| desde \ hacia | green | amber | red |
|---|---|---|---|
| **green** | 0.833 | 0.167 | 0.000 |
| **amber** | 0.000 | 0.000 | 1.000 |
| **red** | 0.143 | 0.000 | 0.857 |

Teórica: verde→verde 0.833, verde→ámbar 0.167, ámbar→rojo 1, rojo→rojo 0.857, rojo→verde 0.143

**Matriz de adyacencia**

| desde \ hacia | green | amber | red |
|---|---|---|---|
| **green** | 1 | 1 | 0 |
| **amber** | 0 | 0 | 1 |
| **red** | 1 | 0 | 1 |

#### Agente Traffic_Light (timeToChange = 15)

**Matriz de transiciones**

| desde \ hacia | green | amber | red |
|---|---|---|---|
| **green** | no han pasado timeToChange − 1 steps | último step antes de cambiar | — |
| **amber** | — | — | pasaron timeToChange steps |
| **red** | pasaron timeToChange steps | — | no han pasado timeToChange steps |

**Matriz de probabilidad (estimada)**

| desde \ hacia | green | amber | red |
|---|---|---|---|
| **green** | 0.929 | 0.071 | 0.000 |
| **amber** | 0.000 | 0.000 | 1.000 |
| **red** | 0.065 | 0.000 | 0.935 |

Teórica: verde→verde 0.929, verde→ámbar 0.071, ámbar→rojo 1, rojo→rojo 0.933, rojo→verde 0.067

**Matriz de adyacencia**

| desde \ hacia | green | amber | red |
|---|---|---|---|
| **green** | 1 | 1 | 0 |
| **amber** | 0 | 0 | 1 |
| **red** | 1 | 0 | 1 |

#### Adyacencia entre agentes

**Matriz de adyacencia entre tipos de agente (renglón percibe o actúa sobre columna)**

| desde \ hacia | Bike | Traffic_Light | Road | Obstacle | Destination |
|---|---|---|---|---|---|
| **Bike** | 1 | 1 | 1 | 0 | 1 |
| **Traffic_Light** | 0 | 0 | 0 | 0 | 0 |
| **Road** | 0 | 0 | 0 | 0 | 0 |
| **Obstacle** | 0 | 0 | 0 | 0 | 0 |
| **Destination** | 0 | 0 | 0 | 0 | 0 |

Bike percibe otras Bike (no entra a una celda ocupada ni cruza su diagonal), el Traffic_Light de la siguiente celda, el sentido de cada Road y su Destination. Los Obstacle no son parte de la red de calles, así que nunca los percibe: sus rutas solo pasan por calles. Traffic_Light solo cambia con el tiempo; Road, Obstacle y Destination son fijos.

#### Red de calles

Matriz de adyacencia de 820 × 820 celdas de calle y semáforo, con 1673 conexiones (promedio 2.04 salidas por celda). Está en `matrices/adyacencia_calles.csv`.

## Servidor (Backend/agents_server.py)

Mismo estilo que `BaseProject/Backend/agents_server.py`:

```
POST /init   {map?, seed?, spawnEvery?}  -> {message}   (también GET, con los últimos valores)
GET  /update                                     -> {message, currentStep, running}
GET  /getAgents                                  -> {positions: [{id, x, y, z}]}   bicis
GET  /getTrafficLights                           -> {positions: [{id, x, z, state}]}  "green" | "amber" | "red"
GET  /getObstacles                               -> {positions: [{id, x, y, z}]}
```

Coordenadas, igual que en el servidor del curso:

- **x** = columna del mapa.
- **z** = `height - renglón - 1` (la y de Mesa).
- **y** = 1. WebGL lo ignora y pone las bicis sobre el suelo.

## La ciudad en WebGL (Frontend)

Está basada en `BaseProject/Frontend` del curso. Usa sus clases (`Scene`,
`Camera3D`, `Object3DProgram`) más `ObjLoader` y `3d-lib` de `Graphics/libs`.
Los archivos siguen el mismo orden: `src/random_agents.ts` tiene el mismo nombre que el
`random_agents.ts` del curso, y `libs/api_connection.ts` el de `api_connection.ts`.
`index.html`, `css/styles.css`, `vite.config.js`, `package.json` y los
`Dockerfile` son los mismos del curso, sin cambios.

| Mapa | Se dibuja |
|---|---|
| `>` `<` `^` `v` | Carril bici rojo con líneas: orilla continua, discontinua entre carriles del mismo sentido, doble continua entre sentidos opuestos, flechas en tramos rectos |
| `S` `s` | Carril bici + línea de alto con *haaientanden* + semáforo de bici (rojo / ámbar / verde) |
| `#` junto a una calle | Casa de canal (5 tipos de frontón) mirando a la calle |
| `#` en el interior de una manzana | Patio con pasto, árboles y tulipanes; si es un tramo largo, un canal |
| `D` | Estacionamiento de bicis |

Requisitos gráficos:

- **Modelos 3D:** todos son low poly (< 2000 vértices), originales y libres.
  Su generador está en `../modelos3d`.
- **Matrices de transformación:**
  - Bici: `T(posición) · Ry(dirección)`.
  - Cada rueda: `bici · T(eje) · Rz(giro)`. El giro sale de la distancia recorrida entre el radio.
- **Fuentes de luz en los semáforos:** cada semáforo tiene una luz puntual
  frente a su lente encendida, del color de esa lente (rojo, ámbar o verde),
  que ilumina el poste, la calle, las casas y las bicis cercanas (Phong con
  atenuación por distancia; hasta 64 luces). Los shaders `vs_city.glsl` y
  `fs_city.glsl` están hechos sobre `vs_phong.glsl` / `fs_phong.glsl` del curso:
  el sol es la luz de Phong, el color sale de cada vértice (Kd del MTL) y cada
  semáforo suma una luz puntual con atenuación, como en `fs_multi_lights_attenuation.glsl`. Además, la
  lente encendida se dibuja sin sombrear, así que se ve igual en sol o en
  sombra. En el panel, "luz del día" va de mediodía a noche y "luz semáforos"
  cambia la intensidad.

Para usar otro mapa:

1. Cambia el import en `Frontend/src/random_agents.ts`.
2. Manda `{"map": "2022_base.txt"}` en `/init` (o cambia el default en
   `agents_server.py`).

Los dos deben usar el mismo archivo. Los mapas están en `Backend/city_files/`
y en `Frontend/assets/maps/`.
