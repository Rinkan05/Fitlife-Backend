from django.urls import path, include, re_path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from .views import (
    # Raíz JSON y mitigación 404 (arquitectura desacoplada: sin vistas HTML en backend)
    api_root_view,
    iniciar_pago_membresia_view,
    retorno_pago_webpay_view,
    pagina_no_encontrada_view,
    # Endpoints API de baja latencia y dashboard
    ValidarAccesoQRApiView,
    DashboardAforoApiView,
    # ViewSets REST
    PlanViewSet,
    UsuarioViewSet,
    MembresiaViewSet,
    ClaseGrupalViewSet,
    ReservaViewSet,
    RegistroAccesoViewSet,
)

# Router para la API REST de DRF
router = DefaultRouter()
router.register(r'planes', PlanViewSet, basename='api-plan')
router.register(r'usuarios', UsuarioViewSet, basename='api-usuario')
router.register(r'membresias', MembresiaViewSet, basename='api-membresia')
router.register(r'clases', ClaseGrupalViewSet, basename='api-clase')
router.register(r'reservas', ReservaViewSet, basename='api-reserva')
router.register(r'registros-acceso', RegistroAccesoViewSet, basename='api-registro-acceso')

urlpatterns = [
    # -------------------------------------------------------------------------
    # 1. RAÍZ API JSON (SIN VISTAS HTML: EL FRONTEND VIVE EN EC2 INDEPENDIENTE)
    # -------------------------------------------------------------------------
    path('', api_root_view, name='api_root'),
    # Pasarela de pagos con Transbank Webpay Plus
    path('pago/iniciar/<int:plan_id>/', iniciar_pago_membresia_view, name='iniciar_pago_membresia'),
    path('pago/retorno/', retorno_pago_webpay_view, name='retorno_pago_webpay'),

    # -------------------------------------------------------------------------
    # 2. ENDPOINTS ESPECIALIZADOS DE LA API REST Y AUTENTICACIÓN JWT
    # -------------------------------------------------------------------------
    # Autenticación JWT (SimpleJWT)
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    # Validación y registro de código QR en milisegundos para torniquetes físicos
    path('api/acceso/escanear-qr/', ValidarAccesoQRApiView.as_view(), name='api_escanear_qr'),
    # Datos de aforo en vivo para dashboards y clientes externos
    path('api/dashboard/aforo/', DashboardAforoApiView.as_view(), name='api_dashboard_aforo'),

    # -------------------------------------------------------------------------
    # 3. CRUD REST COMPLETO (DRF ROUTER)
    # -------------------------------------------------------------------------
    path('api/', include(router.urls)),

    # -------------------------------------------------------------------------
    # 4. MITIGACIÓN DE ERROR 404 CON RE_PATH (CATCH-ALL)
    # -------------------------------------------------------------------------
    # Captura cualquier ruta que no coincida con los patrones anteriores
    re_path(r'^(?P<ruta_inexistente>.*)$', pagina_no_encontrada_view, name='pagina_no_encontrada'),
]
