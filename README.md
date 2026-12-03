# 🏋️ FitLife - Plataforma de Control de Asistencia, Pagos Webpay y API REST

**Evaluación N° 3 y N° 4: Desarrollo Backend & Arquitectura Cloud Segura (30% c/u)**  
**Institución:** INACAP  
**Docente:** Marcelo Alvarado Aravena  
**Caso Asignado:** Proyecto 2 - FitLife  
**Stack Tecnológico:** Python 3.12+, Django 6.1.3, Django REST Framework (DRF), SimpleJWT, PostgreSQL / Amazon RDS, Amazon S3, Amazon API Gateway, Amazon CloudWatch, Gunicorn, Nginx, DuckDNS SSL y Transbank Webpay Plus.

---

## 🌐 Enlaces de Acceso en Producción (AWS EC2)

* **URL Principal en Producción (Dominio Seguro con SSL):**  
  [https://fitlife-inacap.duckdns.org/](https://fitlife-inacap.duckdns.org/)  
  *(Respaldo por IP Elástica: `http://32.192.112.28/`)*
* **Consola Cliente REST API & Autenticación JWT (Evaluación 4):**  
  [https://fitlife-inacap.duckdns.org/api-cliente/](https://fitlife-inacap.duckdns.org/api-cliente/)
* **Endpoints de Tokens JWT:**  
  * Emisión: `POST https://fitlife-inacap.duckdns.org/api/token/`  
  * Renovación: `POST https://fitlife-inacap.duckdns.org/api/token/refresh/`
* **Panel de Administración (Django Admin):**  
  [https://fitlife-inacap.duckdns.org/admin/](https://fitlife-inacap.duckdns.org/admin/)  
  * **Usuario Administrador:** `admin`  
  * **Contraseña:** `admin123`
* **Simulador de Torniquete y Lector QR (Baja Latencia):**  
  [https://fitlife-inacap.duckdns.org/simulador-acceso/](https://fitlife-inacap.duckdns.org/simulador-acceso/)
* **Control de Aforo en Tiempo Real:**  
  [https://fitlife-inacap.duckdns.org/](https://fitlife-inacap.duckdns.org/)
* **Catálogo de Planes y Pago Webpay Plus:**  
  [https://fitlife-inacap.duckdns.org/planes/](https://fitlife-inacap.duckdns.org/planes/)
* **Reserva de Clases Grupales y Lista de Espera:**  
  [https://fitlife-inacap.duckdns.org/clases/](https://fitlife-inacap.duckdns.org/clases/)
* **Endpoints API REST (DRF):**  
  [https://fitlife-inacap.duckdns.org/api/](https://fitlife-inacap.duckdns.org/api/)
* **Informe Técnico Oficial & Banco de Preguntas Oral (Evaluación 4):**  
  [`deploy/INFORME_TECNICO_EVALUACION_4.md`](deploy/INFORME_TECNICO_EVALUACION_4.md)

---

## 📌 Cumplimiento de Requerimientos del Caso (FitLife)

| Requerimiento del Caso | Implementación Técnica | Estado |
| :--- | :--- | :---: |
| **1. CRUD y administración de Planes, Pagos y Estados de Membresía** | Modelos `Plan`, `Pago` y `Membresia` (estados: *Activa*, *Vencida*, *Congelada*). Integración real con **Transbank Webpay Plus** que activa o renueva la membresía automáticamente tras la aprobación bancaria. | ✔ 100% |
| **2. Validación y registro de acceso físico mediante lectura/simulación QR** | Generación de UUID único por socio. Endpoint de **baja latencia** (`/api/acceso/escanear-qr/`) optimizado con `select_related` y auditoría obligatoria en `RegistroAcceso`. Interfaz interactiva de torniquete con respuesta visual instantánea (Concedido/Denegado) y medición de milisegundos. | ✔ 100% |
| **3. Reserva de clases con manejo automático de cupos y lista de espera** | Transacciones atómicas (`transaction.atomic`) y bloqueo de fila (`select_for_update`) en PostgreSQL para evitar condiciones de carrera. Paso automático a **Lista de Espera** cuando el cupo está agotado y **promoción automática** al liberarse un cupo. | ✔ 100% |
| **4. Dashboard de control de aforo en tiempo real** | Tablero en vivo con cálculo de aforo en sala (ventana móvil de permanencia), porcentaje de ocupación respecto a capacidad máxima, ingresos del día y sondeo asíncrono cada 5 segundos vía AJAX. | ✔ 100% |

---

## 🛡️ Rúbrica de Evaluación y Criterios Técnicos

### 1. Base de Datos Relacional PostgreSQL
- Conexión configurada en [`core/settings.py`](core/settings.py) mediante variables de entorno para desarrollo local y producción en AWS EC2.
- Migraciones del ORM aplicadas: `0001_initial.py` y `0002_pago.py`.
- Integridad referencial con llaves foráneas (`ForeignKey`, `OneToOneField`) y transacciones atómicas.

### 2. Uso y Personalización Avanzada del Administrador de Django
- Configurado en [`gimnasio/admin.py`](gimnasio/admin.py):
  - **Badges visuales HTML** con colores para estados de membresía (*Verde*, *Amarillo*, *Rojo*) y estados de reservas.
  - **Acciones masivas:** cambiar estados en lote (*Marcar como Activa/Congelada/Vencida*).
  - **Inlines tabulares:** `ReservaInline` dentro de `ClaseGrupalAdmin` para visualizar y gestionar asistentes directamente.
  - **Búsquedas y filtros predictivos** por socio, plan, fechas y autocompletado en reservas.
  - **Auditoría protegida:** registros de acceso y pagos en modo solo lectura para garantizar trazabilidad.

### 3. Seguridad, Sesiones y Mitigación de Errores
- Manejo de sesiones de usuario con Django Authentication (`login_view`, `logout_view`).
- Decoradores `@login_required` para áreas restringidas (Mi Membresía, Reservas, Pagos).
- Mitigación de rutas inválidas (Error 404) mediante regla `re_path` y plantilla personalizada [`Templates/404.html`](Templates/404.html) con botón directo de retorno al dashboard.
- Protección CSRF configurada con `CSRF_TRUSTED_ORIGINS` para soporte de DuckDNS y Webpay.

### 4. Inteligencia Artificial como Apoyo al Desarrollo
- El archivo [`prompts_ia.md`](prompts_ia.md) detalla cronológicamente las 10 etapas de desarrollo asistido por IA, incluyendo prompts formulados, resultados técnicos, correcciones y optimizaciones.

### 5. Despliegue en AWS Cloud (EC2 + Gunicorn + Nginx + DuckDNS)
- La guía paso a paso basada en la **Receta AWS de INACAP** se encuentra documentada en:
  👉 [`deploy/RECETA_AWS_FITLIFE.md`](deploy/RECETA_AWS_FITLIFE.md)

### 6. Frontend, API y persistencia en PostgreSQL/RDS

El frontend desacoplado (`deploy/frontend`) envía sus operaciones a la URL de API Gateway configurada en `deploy/frontend/js/api.js`. Django/DRF recibe las solicitudes autenticadas con JWT y persiste planes y usuarios usando PostgreSQL. La configuración de la base de datos se lee de variables de entorno; el navegador nunca se conecta directamente a RDS.

- La administración de planes está en `deploy/frontend/planes.html`; las escrituras requieren una cuenta con permisos de staff.
- La administración de usuarios está en `deploy/frontend/usuarios.html`, enlazada desde la navegación del administrador. Las contraseñas se validan y almacenan usando el hash de Django; no se devuelven en la API. Solo staff puede usar `/api/usuarios/`.
- Para que los cambios lleguen a RDS, configura en el backend `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` (endpoint DNS de RDS) y `DB_PORT`. Configura además `FRONTEND_ORIGINS` con el origen HTTPS real del sitio frontend, sin rutas ni barras finales.
- En AWS, permite TCP/5432 en el security group de RDS **solo desde el security group del backend**. No expongas PostgreSQL al frontend ni a Internet.
- Tras desplegar backend, aplica `python manage.py migrate --noinput` y reinicia Gunicorn. Despliega también la carpeta `deploy/frontend` en el servidor estático frontend. El endpoint de API Gateway debe dirigir esas rutas al backend y permitir el origen del frontend en su configuración CORS.

---

## 🚀 Instrucciones de Ejecución Local

### 1. Clonar el Repositorio y Crear Entorno Virtual
```bash
git clone https://github.com/Rinkan05/Fitlife-Backend.git
cd Fitlife-Backend

python -m venv venv
# En Windows:
.\venv\Scripts\activate
# En Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Migraciones y Carga Automática de Datos de Prueba
```bash
python manage.py migrate
python manage.py poblar_datos
```
> El comando `poblar_datos` crea automáticamente:
> - Superusuario: `admin` / `admin123`
> - Socios de prueba (clave: `socio123`):
>   - `juan.activo` (Membresía Activa)
>   - `maria.congelada` (Membresía Congelada)
>   - `carlos.vencido` (Membresía Vencida)
> - Clases grupales con cupos limitados para probar la lista de espera.
> - Planes de entrenamiento.

### 3. Iniciar Servidor de Desarrollo
```bash
python manage.py runserver
```
Accede a `http://127.0.0.1:8000/`.

---

## ☁️ Despliegue en AWS EC2 (Receta INACAP)

Para desplegar en una instancia Ubuntu en AWS EC2 siguiendo la receta oficial de la asignatura, consulta la guía detallada:
📄 [**deploy/RECETA_AWS_FITLIFE.md**](deploy/RECETA_AWS_FITLIFE.md)

Comandos rápidos de aprovisionamiento en la máquina virtual:
```bash
mkdir -p /home/ubuntu/apps && cd /home/ubuntu/apps
git clone https://github.com/Rinkan05/Fitlife-Backend.git fitlife-backend
cd fitlife-backend
chmod +x deploy/setup_ec2.sh
./deploy/setup_ec2.sh
```

---

## 💳 Tarjetas de Prueba para Transbank Webpay Plus (Sandbox)

Al presionar **"Pagar con Webpay Plus"** en `/planes/`:
* **Número de Tarjeta (Crédito Aprobada):** `4051 8856 0044 6623`
* **Vencimiento:** Cualquier fecha futura (ej: `12/28`) | **CVV:** `123`
* **Autenticación Banco Emisor:** RUT `11.111.111-1` | Clave: `123`
* **Tarjeta Rechazada:** `5186 0595 5959 0568`
