# Task Management API - Guía de Instalación

## Prerrequisitos

- Python 3.8+
- Docker y Docker Compose
- PostgreSQL (opcional si usas Docker)
- Redis (opcional si usas Docker)

## Pasos para Levantar el Proyecto

### 1. Clonar el Repositorio

```bash
git clone <repository-url>
cd task_manager
```

### 2. Opción A: Usando Docker (Recomendado)

```bash
# Levantar todos los servicios con Docker Compose
docker-compose up -d

# Verificar que los servicios estén corriendo
docker-compose ps
```

### 3. Opción B: Instalación Local

#### 3.1. Levantar Servicios de Base de Datos

```bash
# Solo levantar PostgreSQL y Redis
docker-compose up -d db redis
```

#### 3.2. Configurar Entorno Virtual de Python

```bash
# Crear entorno virtual
python3 -m venv .venv

# Activar entorno virtual
source .venv/bin/activate

# Actualizar pip
pip install --upgrade pip
```

#### 3.3. Instalar Dependencias de Python

```bash
# Instalar dependencias principales
pip install -r requirements.txt

# Instalar dependencias de testing (opcional)
pip install -r requirements-test.txt
```

#### 3.4. Configurar Variables de Entorno

```bash
# Crear archivo .env (opcional, tiene valores por defecto)
cp .env.example .env
```

Variables de entorno importantes:
- `DATABASE_URL`: URL de conexión a PostgreSQL
- `REDIS_URL`: URL de conexión a Redis
- `SECRET_KEY`: Clave secreta para JWT
- `ENVIRONMENT`: development/production

#### 3.5. Levantar la Aplicación

```bash
# Activar entorno virtual (si no está activo)
source .venv/bin/activate

# Levantar FastAPI
uvicorn app.main:app --reload --port 8000
```

## URLs de Acceso

Una vez levantado el proyecto, accede a:

- **Documentación API (Swagger)**: http://127.0.0.1:8000/docs
- **Documentación Alternativa (ReDoc)**: http://127.0.0.1:8000/redoc
- **Health Check**: http://127.0.0.1:8000/health
- **API Root**: http://127.0.0.1:8000/

## Servicios Externos

### PostgreSQL (Base de Datos)
- **Host**: localhost:5432
- **Database**: taskmanagement
- **Usuario**: user
- **Contraseña**: password

### Redis (Cache y Sesiones)
- **Host**: localhost:6379
- **Database**: 0

## Funcionalidades Principales

### Autenticación y Usuarios
- Registro y login de usuarios
- Autenticación JWT
- Gestión de perfiles de usuario

### Gestión de Equipos
- Crear y administrar equipos
- Invitar miembros
- Asignar roles y permisos

### Gestión de Proyectos
- Crear proyectos dentro de equipos
- Definir objetivos y fechas límite
- Seguimiento de progreso

### Gestión de Tareas
- Crear, asignar y actualizar tareas
- Estados: pendiente, en progreso, completada
- Prioridades y fechas de vencimiento
- Comentarios en tareas

### Dashboard y Reportes
- Vista general de proyectos y tareas
- Métricas de productividad
- Filtros y búsquedas avanzadas

### WebSockets
- Notificaciones en tiempo real
- Actualizaciones de estado de tareas
- Chat de equipo

## Estructura del Proyecto

```
task_manager/
├── app/
│   ├── __init__.py
│   ├── main.py                 # Punto de entrada FastAPI
│   ├── database.py            # Configuración de base de datos
│   ├── models.py              # Modelos SQLAlchemy
│   ├── schemas.py             # Esquemas Pydantic
│   ├── auth/                  # Módulos de autenticación
│   ├── core/
│   │   ├── config.py          # Configuración de la aplicación
│   │   └── security.py        # Utilidades de seguridad
│   ├── dependencies/
│   │   └── auth.py            # Dependencias de autenticación
│   ├── routers/               # Endpoints de la API
│   │   ├── auth.py            # Autenticación y registro
│   │   ├── users.py           # Gestión de usuarios
│   │   ├── teams.py           # Gestión de equipos
│   │   ├── projects.py        # Gestión de proyectos
│   │   ├── tasks.py           # Gestión de tareas
│   │   ├── comments.py        # Sistema de comentarios
│   │   ├── dashboard.py       # Dashboard y métricas
│   │   └── websocket.py       # WebSockets y notificaciones
│   ├── services/              # Lógica de negocio
│   └── utils/                 # Utilidades generales
├── tests/                     # Tests automatizados
├── docker-compose.yml         # Configuración Docker
├── requirements.txt           # Dependencias Python
├── requirements-test.txt      # Dependencias de testing
├── pytest.ini               # Configuración pytest
└── Makefile                  # Comandos automatizados
```

## Ejecutar Tests

```bash
# Activar entorno virtual
source .venv/bin/activate

# Ejecutar todos los tests
pytest

# Ejecutar tests con coverage
pytest --cov=app

# Ejecutar tests específicos
pytest tests/test_auth.py

# Ejecutar tests de integración
pytest tests/integration/
```

## Comandos de Desarrollo

```bash
# Activar entorno virtual
source .venv/bin/activate

# Levantar en modo desarrollo
uvicorn app.main:app --reload --port 8000

# Ver logs de Docker Compose
docker-compose logs -f

# Parar servicios
docker-compose down

# Rebuild servicios
docker-compose up --build -d

# Acceder a la base de datos
docker-compose exec db psql -U user -d taskmanagement

# Acceder a Redis CLI
docker-compose exec redis redis-cli
```

## Uso de la API

### Autenticación

1. **Registrar usuario**:
```bash
POST /auth/register
{
  "email": "usuario@ejemplo.com",
  "password": "contraseña123",
  "full_name": "Usuario Ejemplo"
}
```

2. **Iniciar sesión**:
```bash
POST /auth/login
{
  "username": "usuario@ejemplo.com",
  "password": "contraseña123"
}
```

3. **Usar token en requests**:
```bash
Authorization: Bearer <token_jwt>
```

### Flujo Básico

1. Crear un equipo
2. Invitar miembros al equipo
3. Crear un proyecto dentro del equipo
4. Crear tareas dentro del proyecto
5. Asignar tareas a miembros
6. Actualizar estados y agregar comentarios

## Solución de Problemas Comunes

### Error: "Address already in use"
```bash
# Cambiar puerto
uvicorn app.main:app --reload --port 8001
```

### Error de conexión a base de datos
```bash
# Verificar que PostgreSQL esté corriendo
docker-compose ps

# Restart servicios de base de datos
docker-compose restart db
```

### Error de conexión a Redis
```bash
# Verificar que Redis esté corriendo
docker-compose exec redis redis-cli ping

# Restart Redis
docker-compose restart redis
```

### Problemas con migraciones
```bash
# Crear nueva migración
alembic revision --autogenerate -m "descripción"

# Aplicar migraciones
alembic upgrade head
```

### Limpiar base de datos de pruebas
```bash
# Eliminar archivo de base de datos de pruebas
rm test_taskmanagement.db
```

## Variables de Entorno

Crear archivo `.env` en la raíz del proyecto:

```env
# Base de datos
DATABASE_URL=postgresql://user:password@localhost:5432/taskmanagement

# Redis
REDIS_URL=redis://localhost:6379/0

# Seguridad
SECRET_KEY=tu-clave-secreta-muy-segura
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Aplicación
APP_NAME="Task Management API"
ENVIRONMENT=development
DEBUG=True
```

## Contribución

1. Fork el repositorio
2. Crear una branch feature (`git checkout -b feature/nueva-funcionalidad`)
3. Commit los cambios (`git commit -am 'Agregar nueva funcionalidad'`)
4. Push a la branch (`git push origin feature/nueva-funcionalidad`)
5. Crear Pull Request

## Notas Importantes

- **Entorno Virtual**: Siempre activar el entorno virtual antes de trabajar con el proyecto
- **Docker**: Asegurar que Docker Desktop esté corriendo antes de ejecutar docker-compose
- **Base de Datos**: Las tablas se crean automáticamente al iniciar la aplicación
- **WebSockets**: Para probar WebSockets, usar el archivo de ejemplo en `app/web_socket_example_from_frontend.txt`
- **Seguridad**: Cambiar SECRET_KEY en producción
- **Tests**: Los tests usan una base de datos SQLite separada (`test_taskmanagement.db`)

## API Endpoints Principales

- `GET /` - Información de la API
- `GET /health` - Health check
- `POST /auth/register` - Registro de usuarios
- `POST /auth/login` - Inicio de sesión
- `GET /users/me` - Perfil del usuario actual
- `GET /teams/` - Lista de equipos
- `POST /teams/` - Crear equipo
- `GET /projects/` - Lista de proyectos
- `POST /projects/` - Crear proyecto
- `GET /tasks/` - Lista de tareas
- `POST /tasks/` - Crear tarea
- `GET /dashboard/overview` - Dashboard general
- `WS /ws/{client_id}` - WebSocket para notificaciones

Para ver todos los endpoints disponibles, visita la documentación automática en `/docs` una vez que la aplicación esté corriendo.
