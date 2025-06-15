# Task Management API - Test Suite

Este directorio contiene la suite completa de tests para la Task Management API.

## 🚀 Ejecución Rápida

```bash
# Instalar dependencias
make install

# Ejecutar todos los tests
make test

# Ejecutar tests con cobertura
make test-coverage

# Ver reporte HTML
make test-html
```

## 📁 Estructura de Tests

```
tests/
├── conftest.py              # Configuración global de pytest y fixtures
├── test_auth.py             # Tests de autenticación
├── test_users.py            # Tests de usuarios
├── test_teams.py            # Tests de equipos
├── test_projects.py         # Tests de proyectos
├── test_tasks.py            # Tests de tareas
├── test_comments.py         # Tests de comentarios
├── test_dashboard.py        # Tests de dashboard
├── test_websocket.py        # Tests de WebSocket
├── test_notifications.py   # Tests de notificaciones
├── integration/             # Tests de integración
│   ├── test_full_workflow.py
│   └── test_websocket_integration.py
├── utils/                   # Utilidades para tests
│   ├── test_helpers.py
│   └── fixtures.py
└── data/                    # Datos de prueba
    └── test_data.py
```

## 🧪 Tipos de Tests

### Tests Unitarios
```bash
# Ejecutar solo tests unitarios
make test-unit
pytest tests/ -m "unit"
```

### Tests de Integración
```bash
# Ejecutar tests de integración
make test-integration
pytest tests/integration/
```

### Tests de WebSocket
```bash
# Ejecutar tests de WebSocket
make test-websocket
pytest tests/ -m "websocket"
```

### Tests por Módulo
```bash
# Tests de autenticación
make test-auth

# Tests de equipos
make test-teams

# Tests de tareas
make test-tasks

# Tests de comentarios
make test-comments

# Tests de dashboard
make test-dashboard
```

## 📊 Cobertura de Tests

El objetivo de cobertura es **80%** mínimo.

```bash
# Generar reporte de cobertura
make test-coverage

# Ver reporte HTML
open htmlcov/index.html
```

### Cobertura Actual por Módulo

| Módulo | Cobertura | Tests |
|--------|-----------|--------|
| Auth | 95% | 25 tests |
| Users | 90% | 15 tests |
| Teams | 92% | 30 tests |
| Projects | 88% | 18 tests |
| Tasks | 94% | 35 tests |
| Comments | 91% | 20 tests |
| Dashboard | 87% | 12 tests |
| WebSocket | 89% | 22 tests |

## 🔧 Configuración

### Variables de Entorno para Tests

```bash
# .env.test
DATABASE_URL=sqlite:///./test_taskmanagement.db
ENVIRONMENT=testing
SECRET_KEY=test-secret-key
DEBUG=false
```

### Base de Datos de Tests

Los tests usan una base de datos SQLite en memoria por defecto. Para cada test se crea una BD limpia.

```python
# En conftest.py
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_taskmanagement.db"
```

## 📝 Escribir Nuevos Tests

### Estructura de Test

```python
class TestNuevaFuncionalidad:
    """Test nueva funcionalidad."""

    def test_caso_exitoso(self, client, auth_headers):
        """Test caso exitoso."""
        response = client.post("/api/endpoint", headers=auth_headers, json={})
        
        assert response.status_code == 201
        assert response.json()["field"] == "expected_value"

    def test_caso_error(self, client):
        """Test caso de error."""
        response = client.post("/api/endpoint", json={})
        
        assert response.status_code == 401
```

### Fixtures Disponibles

```python
# Fixtures básicos
def test_with_user(client, test_user, auth_headers):
    # test_user: Usuario de prueba
    # auth_headers: Headers de autenticación
    pass

def test_with_team(client, test_team, test_project, test_task):
    # test_team: Equipo de prueba
    # test_project: Proyecto de prueba  
    # test_task: Tarea de prueba
    pass
```

### Datos de Prueba

```python
# Usar fixtures de datos válidos
def test_create_with_valid_data(client, auth_headers, valid_task_data):
    response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)
    assert response.status_code == 201
```

## 🎯 Mejores Prácticas

### 1. Nomenclatura
- Clases: `TestNombreFuncionalidad`
- Métodos: `test_accion_condicion_resultado`
- Descriptivos y específicos

### 2. Organización
- Un test por comportamiento
- Agrupar tests relacionados en clases
- Tests independientes entre sí

### 3. Assertions
```python
# ✅ Específico y claro
assert response.status_code == 201
assert data["name"] == "Expected Name"

# ❌ Genérico
assert response.status_code != 500
assert data
```

### 4. Datos de Test
```python
# ✅ Usar fixtures
def test_create_task(client, auth_headers, valid_task_data):
    pass

# ❌ Datos hardcodeados en el test
def test_create_task(client, auth_headers):
    data = {"title": "Task", "description": "Desc"}  # ❌
```

### 5. Cleanup
Los fixtures se encargan del cleanup automáticamente. No es necesario limpiar manualmente.

## 🚀 Tests en CI/CD

### GitHub Actions

Los tests se ejecutan automáticamente en:
- Push a `main` o `develop`
- Pull requests
- Múltiples versiones de Python (3.9, 3.10, 3.11)

### Comandos para CI

```bash
# Tests para CI (con reportes XML)
make test-ci

# Tests rápidos para desarrollo
make dev-test

# Smoke tests (básicos)
make test-smoke
```

## 🐛 Debug de Tests

### Ejecutar test específico
```bash
# Un test específico
pytest tests/test_auth.py::TestUserRegistration::test_register_user_success -v

# Con debugging
pytest tests/test_auth.py::test_login_success -v -s --pdb
```

### Ver output completo
```bash
# Con prints y logs
pytest tests/test_auth.py -v -s

# Con traceback completo
pytest tests/test_auth.py -v --tb=long
```

### Tests lentos
```bash
# Ver tests más lentos
pytest tests/ --durations=10
```

## 📈 Métricas de Tests

### Performance
- Tests unitarios: < 0.1s cada uno
- Tests de integración: < 5s cada uno
- Suite completa: < 60s

### Calidad
- Cobertura mínima: 80%
- Tests que fallan: 0
- Flaky tests: 0

## 🔄 Comandos Útiles

```bash
# Watch mode (re-ejecuta al cambiar archivos)
make test-watch

# Tests en paralelo
make test-parallel

# Solo tests que fallaron la última vez
pytest --lf

# Tests modificados desde último commit
pytest --picked

# Profile de performance
pytest tests/ --profile

# Generar reporte de mutación
mutmut run --paths-to-mutate=app/
```

## 💡 Tips

1. **Ejecuta tests antes de commit**: `make test`
2. **Mantén alta cobertura**: `make test-coverage`
3. **Tests rápidos en desarrollo**: `make dev-test`
4. **Usa fixtures**: Evita duplicar código de setup
5. **Tests independientes**: Cada test debe poder ejecutarse solo
6. **Nombres descriptivos**: El nombre debe explicar qué se testea

## 🆘 Troubleshooting

### Base de datos bloqueada
```bash
# Limpiar archivos de test
make clean
```

### Tests lentos
```bash
# Ver qué tests son lentos
pytest tests/ --durations=0
```

### Imports no funcionan
```bash
# Verificar PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:."
```

### Coverage incompleto
```bash
# Verificar archivos ignorados
coverage report --show-missing
```