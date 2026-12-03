from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from .models import Plan, Membresia, ClaseGrupal, Reserva, RegistroAcceso

# ==============================================================================
# SERIALIZERS - FITLIFE BACKEND (DRF)
# ==============================================================================

class UsuarioSimpleSerializer(serializers.ModelSerializer):
    """Información simplificada del socio o usuario del sistema."""
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


class PlanSerializer(serializers.ModelSerializer):
    """Serializer para el CRUD de Planes de suscripción."""
    class Meta:
        model = Plan
        fields = ['id', 'nombre', 'precio', 'duracion_dias']

    def validate_precio(self, value):
        if value <= 0:
            raise serializers.ValidationError('El precio debe ser mayor que cero.')
        return value

    def validate_duracion_dias(self, value):
        if value <= 0:
            raise serializers.ValidationError('La duración debe ser de al menos un día.')
        return value


class UsuarioAdminSerializer(serializers.ModelSerializer):
    """Serializer administrativo; nunca expone ni acepta contraseñas en lectura."""
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)
    plan_actual_id = serializers.SerializerMethodField()
    plan_actual = serializers.SerializerMethodField()
    estado_membresia = serializers.SerializerMethodField()
    fecha_fin_membresia = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'is_active',
            'is_staff',
            'password',
            'plan_actual_id',
            'plan_actual',
            'estado_membresia',
            'fecha_fin_membresia',
        ]
        read_only_fields = ['id', 'is_staff']

    def get_plan_actual_id(self, obj):
        try:
            return obj.membresia.plan_id
        except Membresia.DoesNotExist:
            return None

    def get_plan_actual(self, obj):
        try:
            return obj.membresia.plan.nombre
        except Membresia.DoesNotExist:
            return None

    def get_estado_membresia(self, obj):
        try:
            return obj.membresia.estado
        except Membresia.DoesNotExist:
            return None

    def get_fecha_fin_membresia(self, obj):
        try:
            return obj.membresia.fecha_fin
        except Membresia.DoesNotExist:
            return None

    def validate_password(self, value):
        try:
            validate_password(value, user=self.instance)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({'password': 'La contraseña es obligatoria para crear un usuario.'})
        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password')
        return User.objects.create_user(password=password, **validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=['password'])
        return instance


class MembresiaSerializer(serializers.ModelSerializer):
    """
    Serializer de lectura para Membresías:
    Incluye datos del socio, el plan suscrito y el token UUID para el código QR.
    """
    usuario = UsuarioSimpleSerializer(read_only=True)
    plan = PlanSerializer(read_only=True)
    plan_id = serializers.PrimaryKeyRelatedField(
        queryset=Plan.objects.all(), source='plan', write_only=True
    )
    usuario_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source='usuario', write_only=True
    )
    dias_restantes = serializers.SerializerMethodField()

    class Meta:
        model = Membresia
        fields = [
            'id',
            'usuario',
            'usuario_id',
            'plan',
            'plan_id',
            'fecha_inicio',
            'fecha_fin',
            'estado',
            'codigo_qr',
            'dias_restantes',
        ]
        read_only_fields = ['codigo_qr']

    def get_dias_restantes(self, obj):
        """Calcula cuántos días le quedan a la membresía respecto a la fecha actual."""
        hoy = timezone.localdate()
        if obj.fecha_fin >= hoy:
            return (obj.fecha_fin - hoy).days
        return 0


class AsignarPlanSerializer(serializers.Serializer):
    plan_id = serializers.PrimaryKeyRelatedField(
        queryset=Plan.objects.all(),
        source='plan',
    )


class ClaseGrupalSerializer(serializers.ModelSerializer):
    """
    Serializer para Clases Grupales:
    Expone los cupos ocupados, disponibles y la cantidad de socios en lista de espera.
    """
    cupos_ocupados = serializers.SerializerMethodField()
    cupos_disponibles = serializers.SerializerMethodField()
    en_lista_espera = serializers.SerializerMethodField()

    class Meta:
        model = ClaseGrupal
        fields = [
            'id',
            'nombre',
            'instructor',
            'fecha_hora',
            'cupo_maximo',
            'cupos_ocupados',
            'cupos_disponibles',
            'en_lista_espera',
        ]

    def get_cupos_ocupados(self, obj):
        return obj.reservas.filter(estado='Confirmada').count()

    def get_cupos_disponibles(self, obj):
        ocupados = self.get_cupos_ocupados(obj)
        disponibles = obj.cupo_maximo - ocupados
        return max(0, disponibles)

    def get_en_lista_espera(self, obj):
        return obj.reservas.filter(estado='Espera').count()


class ReservaSerializer(serializers.ModelSerializer):
    """
    Serializer para la consulta de Reservas.
    """
    usuario = UsuarioSimpleSerializer(read_only=True)
    clase_detalle = ClaseGrupalSerializer(source='clase', read_only=True)

    class Meta:
        model = Reserva
        fields = [
            'id',
            'usuario',
            'clase',
            'clase_detalle',
            'estado',
            'fecha_reserva',
        ]
        read_only_fields = ['estado', 'fecha_reserva']


class CrearReservaSerializer(serializers.Serializer):
    """
    Serializer para la acción de reservar una clase:
    Recibe la clase_id a reservar. El usuario se obtiene del request autenticado
    (o parámetro opcional si es gestionado por un administrador).
    """
    clase_id = serializers.IntegerField(required=True)
    usuario_id = serializers.IntegerField(required=False, help_text="Opcional: solo para administradores")


class EscanearQRSerializer(serializers.Serializer):
    """
    Serializer de alta velocidad y baja latencia para el lector/torniquete de acceso QR.
    Valida únicamente el formato UUID antes de consultar la base de datos.
    """
    codigo_qr = serializers.UUIDField(required=True, help_text="UUID del código QR del socio")


class RegistroAccesoSerializer(serializers.ModelSerializer):
    """
    Serializer para auditoría de accesos registrados en torniquetes.
    """
    socio_nombre = serializers.SerializerMethodField()
    socio_username = serializers.CharField(source='membresia.usuario.username', read_only=True)
    plan_nombre = serializers.CharField(source='membresia.plan.nombre', read_only=True)

    class Meta:
        model = RegistroAcceso
        fields = [
            'id',
            'membresia',
            'socio_username',
            'socio_nombre',
            'plan_nombre',
            'fecha_hora',
            'acceso_concedido',
            'motivo',
        ]
        read_only_fields = (
            'id',
            'membresia',
            'socio_username',
            'socio_nombre',
            'plan_nombre',
            'fecha_hora',
            'acceso_concedido',
            'motivo',
        )

    def get_socio_nombre(self, obj):
        user = obj.membresia.usuario
        return user.get_full_name() or user.username


class DashboardAforoSerializer(serializers.Serializer):
    """
    Serializer para el payload del dashboard en tiempo real de control de aforo.
    """
    aforo_actual = serializers.IntegerField()
    capacidad_maxima = serializers.IntegerField()
    porcentaje_ocupacion = serializers.FloatField()
    accesos_hoy = serializers.IntegerField()
    accesos_denegados_hoy = serializers.IntegerField()
    ultima_actualizacion = serializers.DateTimeField()

