# Makefile para Task Management API Tests

.PHONY: help install test test-unit test-integration test-websocket test-coverage test-html test-watch clean lint format

# Variables
PYTHON = python3
PIP = pip3
PYTEST = pytest
PROJECT_NAME = task_manager

help: ## Mostrar esta ayuda
	@echo "Task Management API - Test Commands"
	@echo "=================================="
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Instalar dependencias de desarrollo y testing
	$(PIP) install -r requirements.txt
	$(PIP) install -r requirements-test.txt

test: ## Ejecutar todos los tests
	$(PYTEST) tests/

test-unit: ## Ejecutar solo tests unitarios
	$(PYTEST) tests/ -m "unit" -v

test-integration: ## Ejecutar solo tests de integración
	$(PYTEST) tests/integration/ -v

test-websocket: ## Ejecutar solo tests de WebSocket
	$(PYTEST) tests/ -m "websocket" -v

test-auth: ## Ejecutar solo tests de autenticación
	$(PYTEST) tests/test_auth.py -v

test-teams: ## Ejecutar solo tests de equipos
	$(PYTEST) tests/test_teams.py -v

test-tasks: ## Ejecutar solo tests de tareas
	$(PYTEST) tests/test_tasks.py -v

test-comments: ## Ejecutar solo tests de comentarios
	$(PYTEST) tests/test_comments.py -v

test-dashboard: ## Ejecutar solo tests de dashboard
	$(PYTEST) tests/test_dashboard.py -v

test-coverage: ## Ejecutar tests con reporte de cobertura
	$(PYTEST) tests/ --cov=app --cov-report=html --cov-report=term

test-html: ## Ejecutar tests y generar reporte HTML
	$(PYTEST) tests/ --html=reports/report.html --self-contained-html

test-parallel: ## Ejecutar tests en paralelo
	$(PYTEST) tests/ -n auto

test-watch: ## Ejecutar tests en modo watch (re-ejecuta al cambiar archivos)
	$(PYTEST) tests/ -f

test-performance: ## Ejecutar tests de performance
	$(PYTEST) tests/ -m "performance" --benchmark-only

test-smoke: ## Ejecutar smoke tests (tests básicos)
	$(PYTEST) tests/ -m "smoke" -v

test-ci: ## Ejecutar tests para CI/CD
	$(PYTEST) tests/ --cov=app --cov-report=xml --junitxml=reports/junit.xml

clean: ## Limpiar archivos temporales y reportes
	rm -rf .pytest_cache
	rm -rf htmlcov
	rm -rf reports
	rm -rf .coverage
	find . -name "*.pyc" -delete
	find . -name "__pycache__" -delete

lint: ## Ejecutar linting del código
	flake8 app/ tests/
	mypy app/

format: ## Formatear código con black e isort
	black app/ tests/
	isort app/ tests/

check: ## Ejecutar todas las verificaciones (lint + tests)
	make lint
	make test

setup-test-db: ## Configurar base de datos de testing
	$(PYTHON) -c "from app.database import create_tables; create_tables()"

docker-test: ## Ejecutar tests en Docker
	docker-compose -f docker-compose.test.yml up --build --abort-on-container-exit

# Tests específicos por funcionalidad
test-user-workflow: ## Test completo de workflow de usuario
	$(PYTEST) tests/integration/test_full_workflow.py::TestCompleteUserWorkflow -v

test-team-collaboration: ## Test de colaboración en equipo
	$(PYTEST) tests/integration/test_full_workflow.py::TestTeamCollaborationWorkflow -v

test-project-lifecycle: ## Test de ciclo de vida de proyecto
	$(PYTEST) tests/integration/test_full_workflow.py::TestProjectLifecycleWorkflow -v

# Comandos de desarrollo
dev-setup: ## Configuración completa para desarrollo
	make install
	make setup-test-db
	make test-smoke

dev-test: ## Tests rápidos para desarrollo
	$(PYTEST) tests/ -x --tb=short -q

# Reportes
report-coverage: ## Generar solo reporte de cobertura
	coverage html
	@echo "Reporte de cobertura disponible en htmlcov/index.html"

report-html: ## Generar reporte HTML de tests
	mkdir -p reports
	$(PYTEST) tests/ --html=reports/test_report.html --self-contained-html
	@echo "Reporte HTML disponible en reports/test_report.html"

# Información del proyecto
info: ## Mostrar información del proyecto
	@echo "Project: $(PROJECT_NAME)"
	@echo "Python: $(shell $(PYTHON) --version)"
	@echo "Pytest: $(shell $(PYTEST) --version)"
	@echo "Tests found: $(shell find tests -name 'test_*.py' | wc -l) files"
	@echo "Coverage target: 80%"