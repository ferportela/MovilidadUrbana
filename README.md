# Ciudad ciclista (reto Movilidad Urbana, TC2008B)

Este proyecto consiste en el desarrollo de una simulación multiagente de tráfico urbano que busca representar y analizar el comportamiento de los vehículos dentro de una ciudad, con el objetivo de explorar soluciones que ayuden a reducir la congestión vial. A través de agentes autónomos, cada vehículo se desplaza por las calles siguiendo su dirección correspondiente, respetando los semáforos, evitando obstáculos y colisiones, y buscando llegar a un destino determinado. La simulación utiliza un entorno urbano en 3D, conectado mediante Mesa y WebGL, que permite visualizar el comportamiento de los agentes y la interacción entre ellos en tiempo real. De esta manera, el proyecto busca representar de forma gráfica cómo funciona el tráfico y cómo la coordinación entre vehículos puede contribuir a una movilidad urbana más eficiente.

## Integrantes

- Regina Fernanda Portela Palacios - A01786698
- Santiago Aguilar Mello - A01754105

## Cómo correrla

### Con Docker

Desde esta carpeta:

```bash
docker compose up --build
```

Abre http://localhost:5173.

### Sin Docker

1. Backend (Mesa + Flask, puerto 8585), con el ambiente de conda del curso:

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

2. Frontend (WebGL con Vite, puerto 5173), en otra terminal:

   ```bash
   cd Frontend
   npm install
   npm run dev
   ```

3. Abre http://localhost:5173 con el backend corriendo.

## Video

[Video de la simulación](https://drive.google.com/file/d/1z2LeaoE_-x-RPgQY-VQCabXmtrigj3MT/view?usp=sharing)
