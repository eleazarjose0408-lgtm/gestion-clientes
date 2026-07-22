# Gestion de Clientes

Sistema de gestion de clientes para vendedores, con interfaz web moderna.

## Caracteristicas

- Multiples vendedores con listas independientes
- Agregar, editar y eliminar clientes
- Tipos de servicio con colores personalizables
- Control de asistencia con toggle visual
- Busqueda y filtros en tiempo real
- Estadisticas por vendedor
- Persistencia en archivo JSON

## Requisitos

- Python 3.8+
- Flask

## Instalacion

```bash
pip install flask
```

## Uso

Ejecuta el archivo `Iniciar.bat` (Windows) o:

```bash
python server.py
```

Se abrira automaticamente en tu navegador en `http://127.0.0.1:5000`

## Estructura

```
gestion_clientes/
  server.py              # Backend Flask (API REST)
  templates/index.html   # Frontend HTML/CSS/JS
  Iniciar.bat            # Lanzador rapido (Windows)
  .gitignore
```

## API

| Metodo | Ruta | Descripcion |
|--------|------|-------------|
| GET | `/api/vendedores` | Listar vendedores |
| POST | `/api/vendedores` | Crear vendedor |
| PUT | `/api/vendedores/:id` | Editar vendedor |
| DELETE | `/api/vendedores/:id` | Eliminar vendedor |
| GET | `/api/clientes?vendedor_id=X` | Listar clientes por vendedor |
| POST | `/api/clientes` | Crear cliente |
| PUT | `/api/clientes/:id` | Editar cliente |
| DELETE | `/api/clientes/:id` | Eliminar cliente |
| PATCH | `/api/clientes/:id/asistencia` | Toggle asistencia |
| GET | `/api/servicios` | Listar servicios |
| POST | `/api/servicios` | Crear servicio |
| PUT | `/api/servicios/:name` | Editar servicio |
| DELETE | `/api/servicios/:name` | Eliminar servicio |
