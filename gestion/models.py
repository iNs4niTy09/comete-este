from django.db import models
from django.db.models import Q
from django.contrib.auth.models import User


class Mesa(models.Model):
    numero = models.PositiveIntegerField(unique=True)
    capacidad = models.PositiveIntegerField()
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['numero']

    def __str__(self):
        return f"Mesa {self.numero} - {self.capacidad} personas"


class Reserva(models.Model):

    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('confirmada', 'Confirmada'),
        ('cancelada', 'Cancelada'),
        ('completada', 'Completada'),
    ]

    cliente = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='reservas'
    )

    mesa = models.ForeignKey(
        Mesa,
        on_delete=models.PROTECT,
        related_name='reservas'
    )

    fecha = models.DateField()
    hora = models.TimeField()

    cantidad_personas = models.PositiveIntegerField()

    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default='pendiente'
    )

    observaciones = models.TextField(
        blank=True,
        null=True
    )

    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['fecha', 'hora']

        constraints = [
            models.UniqueConstraint(
                fields=['mesa', 'fecha', 'hora'],
                condition=~Q(estado='cancelada'),
                name='reserva_activa_mesa_fecha_hora_unica'
            )
        ]

        indexes = [
            models.Index(fields=['fecha', 'hora']),
            models.Index(fields=['estado']),
        ]

    def __str__(self):
        return f"Reserva {self.id} - {self.cliente.username}"

class Ingrediente(models.Model):

    UNIDADES = [
        ('unidad', 'Unidad'),
        ('kg', 'Kilogramos'),
        ('g', 'Gramos'),
        ('l', 'Litros'),
        ('ml', 'Mililitros'),
    ]

    nombre = models.CharField(
        max_length=100,
        unique=True
    )

    cantidad = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    unidad = models.CharField(
        max_length=10,
        choices=UNIDADES,
        default='unidad'
    )

    stock_minimo = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    activo = models.BooleanField(default=True)

    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['nombre']

        constraints = [
            models.CheckConstraint(
                condition=Q(cantidad__gte=0),
                name='ingrediente_cantidad_no_negativa'
            ),
            models.CheckConstraint(
                condition=Q(stock_minimo__gte=0),
                name='ingrediente_stock_minimo_no_negativo'
            ),
        ]

        indexes = [
            models.Index(fields=['nombre']),
            models.Index(fields=['activo']),
        ]

    def __str__(self):
        return f"{self.nombre} - {self.cantidad} {self.unidad}"

class Venta(models.Model):

    METODOS_PAGO = [
        ('efectivo', 'Efectivo'),
        ('debito', 'Tarjeta de débito'),
        ('credito', 'Tarjeta de crédito'),
        ('transferencia', 'Transferencia'),
    ]

    monto = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    metodo_pago = models.CharField(
        max_length=20,
        choices=METODOS_PAGO
    )

    registrada_por = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='ventas_registradas'
    )

    numero_boleta = models.CharField(
        max_length=50,
        blank=True
    )

    imagen_boleta = models.ImageField(
        upload_to='boletas/',
        blank=True,
        null=True
    )

    observaciones = models.TextField(
        blank=True
    )

    fecha = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['-fecha']

        indexes = [
            models.Index(fields=['fecha']),
            models.Index(fields=['metodo_pago']),
        ]

    def __str__(self):
        return f"Venta {self.id} - ${self.monto}"

class Pedido(models.Model):

    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('preparacion', 'En preparación'),
        ('listo', 'Listo'),
        ('entregado', 'Entregado'),
        ('cancelado', 'Cancelado'),
    ]

    cliente = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='pedidos'
    )

    descripcion = models.TextField()

    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default='pendiente'
    )

    observaciones = models.TextField(
        blank=True
    )

    creado_en = models.DateTimeField(
        auto_now_add=True
    )

    actualizado_en = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['-creado_en']

        indexes = [
            models.Index(fields=['estado']),
            models.Index(fields=['creado_en']),
        ]

    def __str__(self):
        return f"Pedido {self.id} - {self.cliente.username}"

class RegistroAuditoria(models.Model):

    ACCIONES = [
        ('reserva', 'Cambio en reserva'),
        ('pedido', 'Cambio en pedido'),
        ('inventario', 'Cambio en inventario'),
        ('usuario', 'Cambio en usuario'),
        ('venta', 'Registro de venta'),
    ]

    usuario = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='registros_auditoria'
    )

    accion = models.CharField(
        max_length=20,
        choices=ACCIONES
    )

    descripcion = models.TextField()

    objeto_id = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    fecha = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['-fecha']

        indexes = [
            models.Index(fields=['fecha']),
            models.Index(fields=['accion']),
            models.Index(fields=['usuario']),
        ]

    def __str__(self):
        return (
            f"{self.get_accion_display()} - "
            f"{self.usuario.username} - "
            f"{self.fecha}"
        )
    
class Feedback(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    puntuacion = models.PositiveSmallIntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    comentario = models.TextField()
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback {self.id} - {self.puntuacion} estrellas"