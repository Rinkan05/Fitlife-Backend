#!/bin/bash
# ==============================================================================
# SCRIPT DE APROVISIONAMIENTO Y DESPLIEGUE - FITLIFE EN AWS EC2
# Sistema Operativo objetivo: Ubuntu 22.04 / 24.04 LTS
# ==============================================================================

set -e  # Detener script si algún comando falla
PROJECT_DIR="/home/ubuntu/apps/fitlife-backend"

if [[ ! -d "$PROJECT_DIR" ]]; then
    echo "No se encontró el proyecto en $PROJECT_DIR."
    exit 1
fi

cd "$PROJECT_DIR"
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "Se creó .env desde .env.example. Configura RDS y vuelve a ejecutar este script."
    exit 1
fi

if grep -q '^SECRET_KEY=REEMPLAZAR_' .env || \
   grep -q '^DB_HOST=TU_ENDPOINT_RDS$' .env || \
   grep -q '^ALLOWED_HOSTS=TU_' .env; then
    echo "Configura SECRET_KEY, DB_HOST y ALLOWED_HOSTS en .env antes de desplegar."
    exit 1
fi

if ! grep -q '^FRONTEND_ORIGINS=.' .env; then
    echo "Configura FRONTEND_ORIGINS en .env antes de desplegar."
    exit 1
fi

echo "=========================================================="
echo "    INICIANDO DESPLIEGUE DE FITLIFE BACKEND EN AWS EC2    "
echo "=========================================================="

# 1. Actualización de paquetes del sistema
echo "[1/5] Actualizando paquetes del sistema..."
sudo apt update && sudo apt upgrade -y

# 2. Instalar dependencias del sistema; PostgreSQL se aloja en Amazon RDS.
echo "[2/5] Instalando Python, Nginx y bibliotecas para PostgreSQL..."
sudo apt install -y python3-pip python3-venv python3-dev \
    libpq-dev nginx curl git ufw

# 4. Configurar Entorno Virtual de Python y Dependencias
echo "[3/5] Configurando entorno virtual e instalando requerimientos..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 4. Migraciones y recolección de estáticos
echo "[4/5] Ejecutando migraciones y collectstatic..."
python manage.py migrate --noinput
python manage.py collectstatic --noinput

# 7. Configuración de Gunicorn (Systemd) y Nginx
echo "[5/5] Configurando servicios Systemd y Nginx..."
sudo cp deploy/fitlife.service /etc/systemd/system/fitlife.service
sudo systemctl daemon-reload
sudo systemctl start fitlife
sudo systemctl enable fitlife

# Configurar Nginx
sudo cp deploy/nginx_fitlife.conf /etc/nginx/sites-available/fitlife
sudo ln -sf /etc/nginx/sites-available/fitlife /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx

# Firewall básico
sudo ufw allow 'Nginx Full'
sudo ufw allow OpenSSH
echo "y" | sudo ufw enable || true

echo "=========================================================="
echo "    ✔ DESPLIEGUE COMPLETADO; verifica la conexión a RDS  "
echo "    Accede vía navegador con la IP pública de tu EC2      "
echo "=========================================================="

