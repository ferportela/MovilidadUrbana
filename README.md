# Ciudad ciclista (reto Movilidad Urbana, TC2008B)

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
