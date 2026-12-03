# INFORME TÉCNICO Y GUÍA DE DEFENSA – EVALUACIÓN N.º 4
## Asignatura: Programación Backend (Inacap)
### Proyecto: FitLife Backend – Plataforma de Gestión de Gimnasios y Control de Acceso
**Docente:** Marcelo Alvarado Aravena  
**Ponderación:** 30% (80 pts práctica + 20 pts defensa oral)  
**Dominio de Producción:** [https://fitlife-inacap.duckdns.org/](https://fitlife-inacap.duckdns.org/)  
**Repositorio GitHub:** [https://github.com/Rinkan05/Fitlife-Backend.git](https://github.com/Rinkan05/Fitlife-Backend.git)

---

## 1. INTRODUCCIÓN Y ARQUITECTURA GENERAL

El proyecto **FitLife Backend** es una aplicación desarrollada en **Python / Django** y **Django REST Framework (DRF)**. El repositorio incluye un frontend desacoplado y configuración para conectar Django a PostgreSQL mediante variables de entorno. La configuración de aplicación no demuestra por sí sola que los recursos de AWS estén aprovisionados o funcionando.

### Arquitectura implementada en el código y servicios por verificar
```
[ Navegador ] ──> [ Frontend estático ]
                          │ URL configurada en deploy/frontend/js/api.js
                          ▼
                 [ API Gateway (externo) ]
                          │
                          ▼
                 [ Django / DRF / Gunicorn ]
                          │ DB_* y DB_SSLMODE
                          ▼
                 [ PostgreSQL; RDS si se configura ]
```
El repositorio contiene configuraciones de aplicación/despliegue para Django, CORS y conexión PostgreSQL. **No contiene evidencia de aprovisionamiento** de API Gateway/throttling, RDS, S3, CloudWatch/SNS ni EventBridge/Lambda; tampoco se ha validado una conexión en vivo a AWS. Los detalles de esos servicios se presentan como diseño recomendado o material de estudio, no como componentes ya desplegados.

---

## ACTIVIDAD 1: DESARROLLO Y DOCUMENTACIÓN DE LA API REST (DRF & JWT)

### 1.1 Entidades del Dominio de Negocio
El modelo relacional implementado en `gimnasio/models.py` cuenta con **6 entidades fuertemente interconectadas**:

1. **`Plan`**: Catálogo de suscripciones (`nombre`, `precio`, `duracion_dias`).
2. **`Membresia`**: Suscripción de un socio (`usuario` OneToOneField `auth.User`, `plan`, `fecha_inicio`, `fecha_fin`, `estado` [Activa, Vencida, Congelada], `codigo_qr` UUID único).
3. **`ClaseGrupal`**: Programación deportiva (`nombre`, `instructor`, `fecha_hora`, `cupo_maximo`).
4. **`Reserva`**: Reserva y estado (`usuario`, `clase`, `fecha_reserva`, `estado`). El modelo no declara una restricción `unique_together`; la lógica de reserva debe considerarse al evaluar concurrencia.
5. **`RegistroAcceso`**: Registro de accesos físicos (`membresia`, `fecha_hora`, `acceso_concedido`, `motivo`); la API expone un ViewSet de solo lectura.
6. **`Pago`**: Transacción asociada a usuario y plan (`usuario`, `plan`, `orden_compra`, `monto`, `estado`, `token_ws`).

### 1.2 Endpoints y Catálogo de Operaciones REST

| Método | Endpoint | Descripción | Autenticación Requerida | Códigos de Estado |
|---|---|---|---|---|
| `POST` | `/api/token/` | Emite Access Token (2h) y Refresh Token (7d) | Pública (Credenciales) | `200 OK`, `401 Unauthorized` |
| `POST` | `/api/token/refresh/` | Renueva un Access Token expirado | Pública (Refresh Token) | `200 OK`, `401 Unauthorized` |
| `GET` | `/api/planes/` | Lista todos los planes disponibles | Pública (`AllowAny`) | `200 OK` |
| `POST` | `/api/planes/` | Crea un nuevo plan en el sistema | `Bearer <JWT>` (Admin) | `201 Created`, `401 Unauthorized` |
| `GET` | `/api/planes/{id}/` | Detalle de un plan específico | Pública (`AllowAny`) | `200 OK`, `404 Not Found` |
| `PUT` | `/api/planes/{id}/` | Actualización completa de un plan | `Bearer <JWT>` (Admin) | `200 OK`, `401 Unauthorized` |
| `DELETE` | `/api/planes/{id}/` | Eliminación de un plan | `Bearer <JWT>` (Admin) | `204 No Content`, `401 Unauthorized` |
| `GET/POST/PUT/PATCH/DELETE` | `/api/usuarios/` | Gestión administrativa de cuentas (no expone contraseñas) | Staff | Varios |
| `POST` | `/api/usuarios/{id}/asignar-plan/` | Asigna o reemplaza membresía desde hoy sin crear un pago | Staff | `200 OK`, `400 Bad Request`, `404 Not Found` |
| `GET` | `/api/clases/` | Lista clases con cupos y lista de espera | Pública (`AllowAny`) | `200 OK` |
| `POST` | `/api/clases/` | Programa una nueva clase grupal | `Bearer <JWT>` (Staff) | `201 Created`, `401 Unauthorized` |
| `GET` | `/api/membresias/` | Lista membresías con días restantes y QR | `Bearer <JWT>` | `200 OK`, `401 Unauthorized` |
| `GET` | `/api/reservas/` | Lista reservas activas de socios | `Bearer <JWT>` | `200 OK`, `401 Unauthorized` |
| `POST` | `/api/acceso/escanear-qr/` | Validación en milisegundos de torniquete | Pública (Torniquete físico) | `200 OK`, `403 Forbidden`, `404 Not Found` |
| `GET` | `/api/dashboard/aforo/` | Aforo en sala y porcentaje de ocupación | Pública (`AllowAny`) | `200 OK` |

### 1.3 Mecanismo de Autenticación y Autorización JWT
Implementado mediante `djangorestframework-simplejwt`.
- **Configuración en `core/settings.py`**:
  - `ACCESS_TOKEN_LIFETIME = timedelta(hours=2)`: Ventana de riesgo acotada.
  - `REFRESH_TOKEN_LIFETIME = timedelta(days=7)`: Renovación continua sin re-login.
  - `AUTH_HEADER_TYPES = ('Bearer',)`: Estándar RFC 6750.
  - El permiso global es `IsAuthenticatedOrReadOnly`; los ViewSets pueden aplicar restricciones más estrictas, como staff-only para escribir planes y usuarios, o autenticación y aislamiento por usuario para membresías y reservas.
- **Consola Cliente REST**: Implementada en `/api-cliente/` con JavaScript moderno (`fetch`), que permite autenticarse, refrescar tokens y realizar peticiones CRUD con o sin la cabecera `Authorization: Bearer <token>`, evidenciando la protección en tiempo real.

---

## ACTIVIDAD 2: PRUEBAS DE SEGURIDAD EN EL CICLO DE DESARROLLO (SAST & DAST)

### 2.1 Análisis Estático de Seguridad (SAST) con SonarQube
- **Definición**: Examen del código fuente, dependencias y archivos de configuración sin ejecutar la aplicación.
- **Configuración propuesta** (no se adjunta un informe de ejecución en este repositorio):
  - Archivo `sonar-project.properties`:
    ```properties
    sonar.projectKey=fitlife-backend
    sonar.projectName=FitLife Backend
    sonar.sources=gimnasio,core
    sonar.python.version=3.12
    sonar.exclusions=venv/**,static/**,Templates/**
    ```
  - Ejecución mediante `sonar-scanner`:
    ```bash
    sonar-scanner -Dsonar.host.url=http://localhost:9000 -Dsonar.token=$SONAR_TOKEN
    ```
La configuración actual lee `DEBUG`, `SECRET_KEY` y `ALLOWED_HOSTS` desde el entorno; en producción falla explícitamente si faltan la clave o los hosts. No se debe presentar un hallazgo de SonarQube ni una remediación verificada sin conservar el reporte real del análisis.

### 2.2 Análisis Dinámico de Seguridad (DAST) con OWASP ZAP
- **Definición**: Evaluación de vulnerabilidades en tiempo de ejecución interactuando con la aplicación desplegada sobre HTTPS.
- **Comando de referencia; no se incluye evidencia de que se haya ejecutado**:
  ```bash
  zap-baseline.py -t https://fitlife-inacap.duckdns.org -r reporte_zap.html
  ```
La configuración versionada de Nginx incluye `X-Frame-Options: DENY` y `X-Content-Type-Options: nosniff`. No incluye una directiva HSTS ni un bloque TLS; la terminación HTTPS y la respuesta efectiva en producción requieren verificación en el servidor. No se debe afirmar que OWASP ZAP detectó o confirmó la corrección sin adjuntar los reportes antes/después.

### 2.3 Tabla Comparativa SAST vs DAST

| Criterio | SAST (Static Application Security Testing) | DAST (Dynamic Application Security Testing) |
|---|---|---|
| **Enfoque** | White-box (conoce el código fuente) | Black-box / Gray-box (prueba desde el exterior) |
| **Fase del Ciclo** | Desarrollo temprano / Integración Continua (CI/CD) | Pruebas, Staging y Producción (Runtime) |
| **Herramientas Representativas** | SonarQube, Bandit, Semgrep | OWASP ZAP, Burp Suite, Acunetix |
| **Vulnerabilidades Típicas** | Inyección SQL en código, secretos quemados, librerías obsoletas, código muerto | Configuración de headers HTTP, Cookies sin flags `Secure`/`HttpOnly`, fallos de CORS, desbordamientos en runtime |
| **Ventajas** | Localiza la línea exacta de código que causa el fallo; corrige antes de compilar | Evalúa la infraestructura completa (Servidor Web, Nginx, SSL, Base de Datos); sin falsos positivos de sintaxis |
| **Limitaciones** | No detecta problemas del servidor web ni de red en runtime; alto volumen de advertencias | No indica qué línea de código genera el fallo; se ejecuta tarde en el ciclo de vida |

---

## ACTIVIDAD 3: PROTECCIÓN Y ALMACENAMIENTO DE CONTRASEÑAS

### 3.1 Análisis Criptográfico: Hashing vs Cifrado vs Codificación

```
[ Algoritmos Criptográficos ]
       ├── Hashing (One-Way): Contraseñas (PBKDF2, Argon2, BCrypt). Irreversible.
       ├── Cifrado (Two-Way): Datos en reposo/tránsito (AES-256, RSA). Reversible con clave.
       └── Codificación: Representación binaria a texto (Base64). CERO seguridad.
```

1. **Hashing (Unidireccional)**: Transforma una entrada de longitud variable en una cadena de longitud fija irreversible mediante una función matemática de un solo sentido. Aunque un atacante obtenga el hash, no puede invertirlo matemáticamente para obtener la contraseña original.
2. **Cifrado (Bidireccional)**: Protege la confidencialidad de datos que deben ser recuperados (como números de tarjetas o datos personales) usando algoritmos simétricos (AES-256) o asimétricos (RSA). No es apto para contraseñas porque si la clave criptográfica se compromete, todas las contraseñas quedan expuestas.
3. **Codificación (Encoding - ej: Base64)**: Es una transformación para transmitir datos binarios sobre medios diseñados para texto. **No ofrece ninguna seguridad**, ya que cualquiera puede decodificarlo sin claves.

### 3.2 Salting e Iteraciones contra Rainbow Tables y Fuerza Bruta
- **Salting**: Cadena de bytes pseudoaleatorios criptográficamente seguros generada de manera única por cada usuario antes de aplicar el algoritmo de hashing:
  $$\text{Hash Almacenado} = \text{KDF}(\text{Contraseña} + \text{Salt}, \text{Iteraciones})$$
  - *Función*: Invalida las tablas arcoíris (*rainbow tables* o listas precomputadas de hashes) y garantiza que dos usuarios con la misma contraseña tengan hashes completamente distintos.
- **Iteraciones / Factor de Costo**: Algoritmos como **PBKDF2** aplican miles de rondas de derivación (por defecto 720.000 iteraciones en Django 5/6) o **Argon2** (que impone costo de memoria y paralelismo), haciendo inviable el cracking mediante GPUs.
- **Por qué MD5 y SHA-1 son inseguros**: Fueron diseñados para velocidad de comprobación de integridad, no para almacenamiento de contraseñas. Un atacante moderno con una GPU puede calcular más de $10^{10}$ hashes MD5 por segundo.

### 3.3 Configuración en Django (`PASSWORD_HASHERS`)
En `core/settings.py`:
```python
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
]
```
- **Evidencia en Base de Datos PostgreSQL**:
  ```sql
  SELECT username, password FROM auth_user WHERE username = 'admin';
  ```
  *Resultado real almacenado*:
  ```
  pbkdf2_sha256$720000$c4f7...$z9L0...==
  ```
  - `pbkdf2_sha256`: Algoritmo empleado.
  - `720000`: Número de iteraciones de estiramiento de clave.
  - `c4f7...`: Salt aleatorio único.
  - `z9L0...`: Hash derivado resultante.

---

## ACTIVIDAD 4: EXPOSICIÓN Y CONTROL DE ACCESO CON AMAZON API GATEWAY

**Estado real del repositorio:** el frontend tiene una URL de API configurada y el script `deploy/test_rate_limit.py` puede enviar solicitudes concurrentes a una URL. El script no crea ni configura API Gateway, y su presencia no demuestra que Gateway haya devuelto 429. No hay plantilla IaC ni evidencia de configuración del servicio en AWS.

### 4.1 Selección de Arquitectura: HTTP API vs REST API
La elección entre HTTP API y REST API, su integración con el backend y su costo deben confirmarse en la cuenta AWS. El repositorio no contiene la configuración de API Gateway.

### 4.2 Configuración de Rate Limiting y Throttling
No se documentan límites activos. El script de prueba únicamente observa las respuestas que recibe y no puede atribuir por sí solo un `429` a API Gateway; para reportar resultados se debe guardar la salida real y verificar la configuración del servicio.

### 4.3 Mecanismos de Protección contra Ataques de Denegación de Servicio (DoS / DDoS)
AWS Shield, AWS WAF y el throttling de API Gateway son controles posibles para el diseño objetivo; su activación, reglas, métricas y cobertura deben verificarse directamente en AWS antes de atribuirlos al proyecto.

---

## ACTIVIDAD 5: PERSISTENCIA SEGURA CON AMAZON RDS

**Estado real del repositorio:** Django está configurado para leer credenciales y endpoint PostgreSQL desde `DB_*`, y usa `DB_SSLMODE=require` por defecto fuera de DEBUG. Esto habilita la conexión a RDS cuando se proporcionan valores válidos, pero no prueba que exista una instancia o que la conexión se haya probado. Las restricciones del Security Group y el cifrado en reposo deben verificarse en AWS.

### 5.1 Configuración de la Instancia Amazon RDS PostgreSQL
El motor, tamaño, región, almacenamiento, cifrado y disponibilidad de la instancia real no se pueden confirmar desde este repositorio.

### 5.2 Arquitectura de Red y Grupos de Seguridad (Security Groups)
Como configuración recomendada, permite TCP/5432 en el Security Group de RDS solo desde el Security Group del backend y mantén la base de datos no pública. El estado actual de estas reglas es externo al repositorio y no ha sido verificado.

### 5.3 Cifrado en Reposo y en Tránsito
La aplicación requiere SSL para PostgreSQL en modo producción (`DB_SSLMODE=require`, sobrescribible mediante entorno). El cifrado en reposo, la clave KMS y la conexión efectiva deben comprobarse en la configuración de la instancia RDS.

---

## ACTIVIDAD 6: ALMACENAMIENTO DE ARCHIVOS ESTÁTICOS EN AMAZON S3

**Estado real del repositorio:** no se encontró configuración de bucket S3, IAM Role, política de acceso ni integración de almacenamiento de Django con S3. Los siguientes controles son recomendaciones para una implementación futura, no un estado desplegado.

### 6.1 Configuración del Bucket S3
El nombre, región y existencia del bucket deben confirmarse en AWS; no se fijan en el código fuente.

### 6.2 Políticas de Seguridad y Control de Acceso (recomendaciones)
Si se implementa este almacenamiento, habilita S3 Block Public Access, cifrado por defecto y acceso con un IAM Role de mínimo privilegio. Estas opciones no están configuradas desde el repositorio y deben verificarse en la cuenta AWS.

---

## ACTIVIDAD 7: MONITOREO Y NOTIFICACIÓN CON AMAZON CLOUDWATCH

**Estado real del repositorio:** no se encontró definición de métricas, alarmas CloudWatch, tema SNS ni suscripción. Los valores siguientes describen un ejemplo de diseño y deben implementarse y probarse en AWS.

### 7.1 Métrica Monitorizada
- **Ejemplo de diseño**: `CPUUtilization` de EC2, periodo de 5 minutos y estadística promedio (`Average`).

### 7.2 Configuración de Alarma
- **Ejemplo de alarma**: CPU superior a 80% durante dos periodos consecutivos de cinco minutos.

### 7.3 Configuración de Alertas con Amazon SNS
Una alarma podría notificar mediante SNS después de crear y confirmar la suscripción del destinatario en AWS.

---

## ACTIVIDAD 8: ESTRATEGIA DE RESPALDO Y RECUPERACIÓN

**Estado real del repositorio:** no se encontró una regla EventBridge, función Lambda ni política IAM para snapshots. La retención, RPO y RTO de RDS dependen de la configuración real; no se han medido ni verificado.

### 8.1 Respaldos Nativos en Amazon RDS
Configura y verifica la retención de backups automáticos y PITR en la instancia RDS. No se dispone de evidencia de la política actual ni de snapshots previos a despliegues.

### 8.2 Arquitectura propuesta para Respaldos cada 7 Horas (Requerimiento Especial)
Si la pauta exige snapshots cada siete horas, puede evaluarse una programación `rate(7 hours)` de EventBridge con Lambda y permisos IAM mínimos. Debe desplegarse, monitorearse y probarse en la cuenta correspondiente; el repositorio no implementa esta solución.

```
[ Amazon EventBridge (rate(7 hours)) ]
      │
      ▼
[ AWS Lambda Function ] (Python 3.12 / boto3)
      │
      ▼ (Llamada API rds.create_db_snapshot)
[ Amazon RDS PostgreSQL ] ──> Genera snapshot: fitlife-backup-YYYY-MM-DD-HH
```

La función necesita validación de errores, idempotencia, retención/limpieza, permisos acotados al ARN de RDS y una prueba de restauración.

### 8.3 Procedimiento de Recuperación ante Desastres (RTO & RPO)
Los objetivos RPO/RTO deben definirse con el responsable del sistema y medirse mediante un ejercicio de recuperación. No se asignan valores garantizados sin evidencia de respaldos y pruebas de restauración.

---

## BANCO DE PREGUNTAS DEL EXAMEN ORAL (20 PUNTOS)
### Guía Completa de Respuestas Técnicas para el Estudiante

Las respuestas modelo que describen componentes AWS son material conceptual. No deben formularse como afirmaciones sobre el entorno FitLife sin verificar primero que el servicio esté desplegado y conservar evidencia (capturas, configuración o logs).

---

### BLOQUE A: ARQUITECTURA BACKEND Y APIS REST

#### Pregunta A.1: ¿Cuáles son las ventajas de una arquitectura desacoplada frente a una monolítica tradicional, y qué impacto tiene el uso de tokens JWT en la escalabilidad del backend?
> **Respuesta Modelo:**  
> "Una API desacoplada permite desplegar frontend y backend por separado. JWT puede evitar sesiones de aplicación en los endpoints que usan JWT, aunque no vuelve stateless a toda la aplicación si también se usan sesiones. En esta configuración, el token incluye identificadores y datos estándar; no se debe asumir que contiene un rol sin verificar sus claims."

#### Pregunta A.2: Explique el ciclo de vida de un token JWT: ¿por qué se utilizan dos tipos de tokens (Access y Refresh) en lugar de uno solo con larga duración?
> **Respuesta Modelo:**  
> "Se utilizan dos tokens para resolver el dilema fundamental entre **seguridad y usabilidad**.  
> El **Access Token** viaja en la cabecera HTTP de cada petición (`Authorization: Bearer <token>`). Debido a esto, tiene una mayor superficie de exposición a intercepciones. Para mitigar este riesgo, su tiempo de vida es muy corto (en FitLife configuramos 2 horas). Si un atacante intercepta un Access Token, solo dispondrá de una ventana de tiempo muy reducida para utilizarlo.  
> En cambio, el **Refresh Token** tiene una vida prolongada (7 días) y **nunca** se envía en las peticiones API normales; únicamente se envía de forma aislada al endpoint seguro `/api/token/refresh/` cuando el Access Token expira. De este modo, el usuario no es forzado a ingresar usuario y contraseña continuamente, y si un Access Token es robado, el impacto expira rápidamente."

#### Pregunta A.3: ¿Qué diferencia existe entre los códigos de estado HTTP 401 Unauthorized y 403 Forbidden? Dé un ejemplo de cada uno en el contexto de su API.
> **Respuesta Modelo:**  
> "La diferencia radica en la **identidad** versus los **permisos**:  
> - **HTTP 401 Unauthorized**: Significa 'Falta de autenticación'. El servidor no sabe quién es el cliente. En FitLife, ocurre cuando un cliente envía una petición `POST /api/planes/` sin la cabecera `Authorization: Bearer <token>` o con un token expirado o firma inválida. El cliente debe autenticarse para continuar.  
> - **HTTP 403 Forbidden**: Significa 'Identidad reconocida, pero acceso denegado'. El servidor sabe perfectamente quién es el usuario, pero carece de los privilegios suficientes para realizar esa acción. En FitLife, si el socio 'carlos.vencido' se autentica con su JWT e intenta modificar la capacidad máxima de una clase (`PUT /api/clases/1/`), el servidor responde con 403 Forbidden porque ese endpoint requiere rol de administrador o staff."

#### Pregunta A.4: ¿Cómo maneja Django REST Framework la serialización y deserialización de datos, y qué validaciones implementó en sus serializers?
> **Respuesta Modelo:**  
> "Un serializer en DRF cumple una doble función bidireccional:  
> 1. **Serialización**: Convierte instancias de modelos complejos de Django y QuerySets de PostgreSQL en formatos nativos de Python que luego son renderizados como JSON para enviarse al cliente HTTP.  
> 2. **Deserialización y Validación**: Toma datos en formato JSON enviados por el cliente (`request.data`), valida los tipos de datos, restricciones del modelo y reglas de negocio personalizadas mediante `is_valid()`, y si todo es correcto, los transforma en objetos listos para guardarse en la base de datos con `save()`.  
> En FitLife implementamos campos calculados con `SerializerMethodField` (como `dias_restantes` en `MembresiaSerializer` y `cupos_disponibles` en `ClaseGrupalSerializer`), y validaciones estrictas en el torniquete físico para que códigos QR con formato UUID incorrecto sean rechazados inmediatamente con `HTTP 400 Bad Request` antes de tocar la base de datos."

#### Pregunta A.5: Si su API necesita soportar operaciones de lectura concurrentes masivas (por ejemplo, consulta de aforo o catálogo de planes), ¿qué estrategias a nivel de base de datos y backend implementaría?
> **Respuesta Modelo:**  
> "Implementaría tres estrategias fundamentales:  
> 1. **Indexación y optimización de consultas**: Crear índices B-Tree en campos de filtrado recurrente (como `codigo_qr` y `fecha_fin`), y utilizar `select_related()` y `prefetch_related()` en Django para evitar el problema de consultas $N+1$.  
> 2. **Capa de Caché en Memoria (Amazon ElastiCache / Redis)**: Las respuestas de endpoints de lectura masiva como `/api/planes/` o métricas de aforo pueden almacenarse en Redis durante 60 segundos con invalidación automática cuando un plan cambia, reduciendo las consultas a la base de datos en más de un 95%.  
> 3. **Read Replicas en Amazon RDS**: Desplegar una o más réplicas de lectura en RDS PostgreSQL. Django permite configurar enrutadores de base de datos (`DATABASE_ROUTERS`) para dirigir automáticamente todas las lecturas (`GET`) a las réplicas y reservar la base de datos primaria exclusivamente para transacciones de escritura (`POST`, `PUT`, `DELETE`)."

---

### BLOQUE B: SEGURIDAD, CRIPTOGRAFÍA Y PRUEBAS

#### Pregunta B.1: ¿Por qué el hashing de contraseñas es unidireccional y cómo protege el 'salt' contra ataques de tablas arcoíris (rainbow tables)?
> **Respuesta Modelo:**  
> "El hashing es unidireccional porque está basado en funciones matemáticas trampa que son computacionalmente sencillas de calcular hacia adelante (convertir texto en hash), pero computacionalmente imposibles de invertir para recuperar la contraseña original.  
> Una tabla arcoíris es un diccionario de contraseñas comunes precalculadas con sus respectivos hashes. Si dos usuarios usan la contraseña 'password123' sin salt, sus hashes son idénticos y el atacante los identifica de inmediato. El **salt** es una cadena pseudoaleatoria única generada para cada usuario que se concatena con la contraseña antes de aplicar el algoritmo. Esto hace que cada hash sea matemáticamente único en todo el sistema, obligando al atacante a crackear cada contraseña de forma individual mediante fuerza bruta, invalidando cualquier tabla precalculada."

#### Pregunta B.2: Compare PBKDF2, Argon2 y BCrypt: ¿cuál seleccionó en su configuración de Django y por qué?
> **Respuesta Modelo:**  
> "Los tres son algoritmos modernos de derivación de claves diseñados para ser lentos y resistentes a ataques:  
> - **PBKDF2**: Aplica miles de iteraciones de una función pseudoaleatoria (como HMAC-SHA256). Es el estándar oficial de NIST y viene habilitado por defecto en Django con 720.000 iteraciones. Su limitación es que es vulnerable a aceleración por hardware dedicado (ASICs/GPUs) porque no requiere mucha memoria.  
> - **BCrypt**: Utiliza una variante de Blowfish y tiene costo de computación configurable, pero su límite de longitud de entrada es de 72 bytes.  
> - **Argon2**: Ganador del Concurso de Hashing de Contraseñas (PHC). Es el más avanzado de la industria porque es 'memory-hard' (requiere bloques configurables de memoria RAM), lo que anula la ventaja de las GPUs y granjas de ASICs.  
> En FitLife configuramos `PBKDF2PasswordHasher` como algoritmo primario por máxima compatibilidad y estabilidad en Django sin requerir librerías C externas en el sistema operativo, manteniendo `Argon2` y `BCrypt` en `PASSWORD_HASHERS` para permitir actualización transparente si se instalan sus extensiones."

#### Pregunta B.3: ¿Cuál es la diferencia fundamental entre SAST y DAST, y qué tipo de vulnerabilidades detecta cada uno que el otro no puede ver?
> **Respuesta Modelo:**  
> "La diferencia fundamental es que **SAST es análisis estático de código fuente (White-box)** y **DAST es análisis dinámico en tiempo de ejecución (Black-box)**.  
> - **Lo que SAST ve y DAST no puede ver**: Rutas de código ocultas o no alcanzadas por la interfaz, claves secretas o tokens API quemados en archivos de configuración, funciones obsoletas o vulnerables en el código, y llamadas inseguras a nivel de sintaxis.  
> - **Lo que DAST ve y SAST no puede ver**: Cabeceras de seguridad del servidor web en vivo (como `X-Frame-Options` o `HSTS` en Nginx), cookies sin banderas `Secure` o `HttpOnly` emitidas en runtime, certificados SSL/TLS mal configurados, problemas de CORS en peticiones cruzadas reales y respuestas del servidor ante desbordamientos o ráfagas de tráfico."

#### Pregunta B.4: En su análisis con SonarQube u OWASP ZAP, mencione un hallazgo crítico o de severidad media y explique detalladamente cómo lo corrigió en el código o servidor.
> **Respuesta Modelo:**  
> "Para responder con evidencia, presentaría el reporte real del escaneo y el cambio asociado. En el repositorio actual, Nginx configura `X-Frame-Options: DENY` y `X-Content-Type-Options: nosniff`; no hay HSTS en la configuración versionada ni evidencia de escaneos ZAP antes/después. HSTS solo debe habilitarse y validarse en el terminador HTTPS real."

#### Pregunta B.5: ¿Por qué nunca se debe utilizar Base64 para almacenar o proteger información confidencial como contraseñas o tokens?
> **Respuesta Modelo:**  
> "Porque **Base64 no es un algoritmo criptográfico ni de seguridad; es un esquema de codificación de datos binarios a texto ASCII**.  
> El propósito de Base64 es permitir que datos binarios (como imágenes o firmas) viajen por protocolos diseñados solo para texto (como correos SMTP o URLs). Cualquier persona o script que obtenga una cadena en Base64 puede transformarla de vuelta al texto original en microsegundos usando una función estándar sin requerir ninguna clave ni esfuerzo computacional. Tratar Base64 como seguridad es incurrir en 'seguridad por oscuridad' absoluta."

---

### BLOQUE C: ARQUITECTURA CLOUD Y SERVICIOS AWS

#### Pregunta C.1: Explique el principio de menor privilegio aplicado a la configuración del Security Group de Amazon RDS.
> **Respuesta Modelo:**  
> "El principio de menor privilegio exige conceder solo los accesos necesarios. Para RDS, la regla recomendada es permitir TCP/5432 desde el Security Group del backend y no desde Internet. En FitLife, la regla real debe comprobarse en AWS antes de afirmar que está aplicada."

#### Pregunta C.2: ¿Cuál es el propósito de habilitar 'Block Public Access' y cifrado SSE-S3 en un bucket de Amazon S3 destinado a assets del proyecto?
> **Respuesta Modelo:**  
> "En un diseño con S3, conviene garantizar la **confidencialidad del almacenamiento**:
> - **Block Public Access (BPA)**: Reduce el riesgo de exponer accidentalmente el bucket mediante ACL o políticas públicas.
> - **Cifrado SSE-S3**: Protege los objetos en reposo con claves administradas por S3. En FitLife, la existencia de un bucket y estos controles requiere verificación en AWS."

#### Pregunta C.3: ¿Cómo funciona el mecanismo de Token Bucket utilizado por Amazon API Gateway para el Throttling y qué ocurre cuando se supera el Burst Limit?
> **Respuesta Modelo:**  
> "Cuando está configurado, API Gateway usa límites de tasa y ráfaga para regular solicitudes. Los valores exactos dependen del stage o usage plan; no hay evidencia en el repositorio de que FitLife tenga 2 req/s y burst 5. Una respuesta 429 debe correlacionarse con los logs para atribuir su origen."

#### Pregunta C.4: ¿Qué ventajas operativas ofrece desplegar la base de datos en Amazon RDS en lugar de instalar PostgreSQL manualmente dentro de la misma máquina EC2?
> **Respuesta Modelo:**  
> "Aunque instalar PostgreSQL en la misma máquina EC2 puede parecer más económico inicialmente, representa graves desventajas operativas:  
> 1. **Competencia de recursos**: PostgreSQL y Django competirían por la misma memoria RAM y CPU de la instancia EC2, provocando que picos de tráfico web degraden la base de datos y viceversa.  
> 2. **Gestión de Respaldos**: En RDS, los backups diarios y el Point-in-Time Recovery son completamente automáticos y no consumen I/O del servidor de aplicaciones.  
> 3. **Alta Disponibilidad y Mantenimiento**: RDS permite configurar despliegues Multi-AZ con réplica síncrona en otra zona de disponibilidad y realiza parches de seguridad del sistema operativo y del motor sin intervención manual.  
> 4. **Aislamiento de Seguridad**: La base de datos reside en una VPC privada aislada, lo que significa que un compromiso del servidor web no otorga acceso de superusuario al host de la base de datos."

#### Pregunta C.5: ¿Cómo se complementan AWS WAF, AWS Shield y API Gateway para mitigar ataques DDoS a gran escala?
> **Respuesta Modelo:**  
> "Trabajan en una estrategia de **defensa en capas (Defense in Depth)**:  
> - **AWS Shield Standard** opera en las **Capas 3 (Red) y 4 (Transporte)**: Mitiga automáticamente y en tiempo real ataques de inundación masiva como SYN floods, UDP reflections y ataques volumétricos a nivel de infraestructura global de AWS.  
> - **Amazon API Gateway** actúa como el punto de entrada perimetral: Aplica validaciones de esquema, autenticación y límites de tasa (Throttling), absorbiendo ráfagas anómalas en el borde de la red de AWS sin transferir carga a las instancias internas.  
> - **AWS WAF (Web Application Firewall)** opera en la **Capa 7 (Aplicación)**: Inspecciona el contenido HTTP/HTTPS profundo, bloqueando inyecciones SQL, Cross-Site Scripting (XSS), bots maliciosos y atacantes que superen tasas de peticiones por IP mediante reglas personalizadas."

---

### BLOQUE D: RESILIENCIA, MONITOREO Y OPERACIONES

#### Pregunta D.1: En Amazon CloudWatch, ¿qué métricas considera fundamentales para monitorear la salud de un backend Django y qué acciones automatizadas se pueden asociar a una alarma?
> **Respuesta Modelo:**  
> "Las métricas fundamentales son:  
> 1. **`CPUUtilization` (EC2)**: Permite detectar bucles infinitos, saturación de hilos de Gunicorn o picos de tráfico no previstos.  
> 2. **`StatusCheckFailed_System` / `StatusCheckFailed_Instance` (EC2)**: Indican pérdida de conectividad o fallas en el hardware subyacente del hipervisor.  
> 3. **`DatabaseConnections` y `FreeStorageSpace` (RDS)**: Permiten vigilar el agotamiento del pool de conexiones o el llenado de disco.  
> 4. **`4XXError` y `5XXError` (API Gateway / Balanceador)**: Avisan sobre errores masivos en la lógica de negocio o caídas del servicio backend.  
> **Acciones automatizadas asociadas**:  
> - Enviar alertas inmediatas por correo electrónico o SMS a través de **Amazon SNS**.  
> - Disparar políticas de **Auto Scaling** para lanzar automáticamente más instancias EC2 y balancear la carga.  
> - Ejecutar acciones de **EC2 Auto-Recovery** para reiniciar o migrar la instancia automáticamente si falla el chequeo de hardware."

#### Pregunta D.2: Explique la arquitectura y los componentes necesarios para implementar un respaldo automatizado de base de datos cada 7 horas en AWS.
> **Respuesta Modelo:**  
> "Para snapshots cada siete horas se puede diseñar una solución desacoplada con EventBridge y Lambda:
> 1. **Amazon EventBridge**: Crear una programación `rate(7 hours)` y configurarla para invocar una función Lambda.
> 2. **AWS Lambda (Función en Python con `boto3`)**: EventBridge invoca la función Lambda pasando como destino la función de backup. La función ejecuta la llamada al SDK de AWS: `rds_client.create_db_snapshot(DBSnapshotIdentifier=f'fitlife-snapshot-{timestamp}', DBInstanceIdentifier='fitlife-db')`.  
> 3. **IAM Role**: Conceder a Lambda únicamente las acciones RDS necesarias sobre el recurso específico.
> Esta es una propuesta de diseño; FitLife no tiene evidencia de que estos recursos estén desplegados."

#### Pregunta D.3: ¿Qué es el RPO y el RTO en un plan de continuidad de negocio y cuáles son los valores de su solución ante una pérdida total de la instancia backend?
> **Respuesta Modelo:**  
> "Son los dos indicadores clave de recuperación ante desastres:  
> - **RPO (Recovery Point Objective - Objetivo de Punto de Recuperación)**: Es la cantidad máxima tolerable de datos que se pueden perder medida en tiempo. El valor real depende de la frecuencia de backups y de la configuración RDS; se debe validar, no asumir.
> - **RTO (Recovery Time Objective - Objetivo de Tiempo de Recuperación)**: Es el tiempo máximo que puede transcurrir desde el desastre hasta que el servicio vuelve a estar completamente operativo para los usuarios.  
> El RTO debe medirse con una prueba de recuperación que incluya infraestructura, base de datos y DNS; no hay una medición de FitLife que permita garantizar un tiempo específico."

#### Pregunta D.4: Si un cliente reporta que recibe constantemente errores HTTP 429 Too Many Requests, ¿qué pasos de diagnóstico seguiría para determinar si se trata de un ataque DoS o un falso positivo?
> **Respuesta Modelo:**  
> "Seguiría el siguiente flujo de auditoría:  
> 1. **Revisión de logs en Amazon CloudWatch / Nginx Access Logs**: Filtrar las peticiones que retornaron 429 e inspeccionar la dirección IP de origen, el `User-Agent` y los endpoints solicitados.  
> 2. **Patrón de consumo**: Si las peticiones provienen de una única IP o bloque CIDR con un User-Agent genérico (como `python-requests` o `curl`) solicitando cientos de recursos por segundo en endpoints variados, se trata claramente de un bot o ataque DoS.  
> 3. **Identificación de falsos positivos**: Si la IP pertenece a una sucursal física del gimnasio (por ejemplo, 3 torniquetes escaneando QRs simultáneamente detrás de una misma NAT pública), el límite por IP es demasiado restrictivo. La solución es ajustar el **Usage Plan** en API Gateway para asociar una **API Key** o autenticación JWT específica para los torniquetes, otorgándoles un límite de tasa superior (por ejemplo, 20 req/s), aislando el tráfico operativo legítimo del tráfico web general."

#### Pregunta D.5: ¿Por qué es una mala práctica almacenar archivos estáticos y subidos por usuarios dentro del sistema de archivos local de la instancia EC2 en un entorno productivo?
> **Respuesta Modelo:**  
> "Es una mala práctica por tres razones críticas de ingeniería:  
> 1. **Incompatibilidad con el Auto Scaling**: Si la aplicación escala y se crean 2 o más instancias EC2 para soportar la carga, un archivo subido por un usuario a la instancia A no existirá en la instancia B. El usuario verá imágenes rotas dependiendo de qué servidor atienda su petición.  
> 2. **Instancias efímeras y pérdida de datos**: Si la instancia EC2 sufre una falla de hardware, se reinicia o se termina para reemplazarla por una versión más nueva, todos los archivos almacenados en su disco local se destruyen permanentemente.  
> 3. **Rendimiento y costo**: Los servidores de aplicaciones como Gunicorn/Django no deben gastar ciclos de CPU ni memoria sirviendo archivos estáticos pesados. Al delegar el almacenamiento a **Amazon S3** (y opcionalmente Amazon CloudFront como CDN), el contenido se entrega desde la red perimetral con alta velocidad y disponibilidad del 99.999999999% (11 nueves de durabilidad)."

---

## 9. CONCLUSIONES Y ESTADO DE EVIDENCIA

El repositorio implementa una aplicación Django/DRF con autenticación JWT, CRUD de planes y cuentas administrativas, permisos de API y configuración PostgreSQL por entorno. También documenta el despliegue EC2 y el uso de SSL para la conexión PostgreSQL en producción. No se puede afirmar cumplimiento total de la rúbrica sin revisar la pauta original, desplegar/verificar los recursos AWS y conservar evidencia de pruebas.

Pendiente de evidencia externa al repositorio: conectividad real a RDS; reglas de Security Groups; API Gateway y throttling; HTTPS/HSTS en el terminador real; S3/IAM; análisis SAST/DAST; alarmas CloudWatch/SNS; backups, restauración y medición de RPO/RTO.
