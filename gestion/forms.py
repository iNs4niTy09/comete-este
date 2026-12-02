from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import UserCreationForm

from .models import Reserva, Mesa, Ingrediente, Venta, Pedido, Feedback

class ReservaForm(forms.ModelForm):

    class Meta:
        model = Reserva
        fields = [
            'mesa',
            'fecha',
            'hora',
            'cantidad_personas',
            'observaciones',
        ]

        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date'}),
            'hora': forms.TimeInput(attrs={'type': 'time'}),
            'cantidad_personas': forms.NumberInput(
                attrs={'min': 1}
            ),
            'observaciones': forms.Textarea(
                attrs={'rows': 3}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['mesa'].queryset = Mesa.objects.filter(
            activa=True
        ).order_by('numero')

    def clean_fecha(self):
        fecha = self.cleaned_data['fecha']

        if fecha < timezone.localdate():
            raise ValidationError(
                'No puedes realizar una reserva para una fecha pasada.'
            )

        return fecha

    def clean(self):
        cleaned_data = super().clean()

        mesa = cleaned_data.get('mesa')
        fecha = cleaned_data.get('fecha')
        hora = cleaned_data.get('hora')
        cantidad_personas = cleaned_data.get('cantidad_personas')

        if mesa and cantidad_personas:
            if cantidad_personas > mesa.capacidad:
                self.add_error(
                    'cantidad_personas',
                    f'La mesa seleccionada tiene capacidad máxima '
                    f'para {mesa.capacidad} personas.'
                )

        if mesa and fecha and hora:
            existe = Reserva.objects.filter(
                mesa=mesa,
                fecha=fecha,
                hora=hora
            ).exclude(
                estado='cancelada'
            )

            if self.instance.pk:
                existe = existe.exclude(pk=self.instance.pk)

            if existe.exists():
                raise ValidationError(
                    'La mesa seleccionada ya tiene una reserva '
                    'para esa fecha y hora.'
                )

        return cleaned_data

class MesaForm(forms.ModelForm):

    class Meta:
        model = Mesa
        fields = [
            'numero',
            'capacidad',
            'activa',
        ]

        widgets = {
            'numero': forms.NumberInput(attrs={'min': 1}),
            'capacidad': forms.NumberInput(attrs={'min': 1}),
        }

    def clean_numero(self):
        numero = self.cleaned_data['numero']

        if numero <= 0:
            raise ValidationError(
                'El número de la mesa debe ser mayor que 0.'
            )

        return numero

    def clean_capacidad(self):
        capacidad = self.cleaned_data['capacidad']

        if capacidad <= 0:
            raise ValidationError(
                'La capacidad debe ser mayor que 0.'
            )

        return capacidad

class UsuarioRolForm(forms.Form):

    rol = forms.ChoiceField(
        choices=[
            ('Cliente', 'Cliente'),
            ('Empleado', 'Empleado'),
            ('Administrador', 'Administrador'),
        ],
        label='Rol'
    )

class IngredienteForm(forms.ModelForm):

    class Meta:
        model = Ingrediente
        fields = [
            'nombre',
            'cantidad',
            'unidad',
            'stock_minimo',
            'activo',
        ]

        widgets = {
            'cantidad': forms.NumberInput(
                attrs={'min': 0, 'step': '0.01'}
            ),
            'stock_minimo': forms.NumberInput(
                attrs={'min': 0, 'step': '0.01'}
            ),
        }

    def clean_cantidad(self):
        cantidad = self.cleaned_data['cantidad']

        if cantidad < 0:
            raise ValidationError(
                'La cantidad de stock no puede ser negativa.'
            )

        return cantidad

    def clean_stock_minimo(self):
        stock_minimo = self.cleaned_data['stock_minimo']

        if stock_minimo < 0:
            raise ValidationError(
                'El stock mínimo no puede ser negativo.'
            )

        return stock_minimo

class VentaForm(forms.ModelForm):

    class Meta:
        model = Venta
        fields = [
            'monto',
            'metodo_pago',
            'numero_boleta',
            'imagen_boleta',
            'observaciones',
        ]

        widgets = {
            'monto': forms.NumberInput(
                attrs={'min': '1', 'step': '0.01'}
            ),
            'observaciones': forms.Textarea(
                attrs={'rows': 3}
            ),
        }

    def clean_monto(self):
        monto = self.cleaned_data['monto']

        if monto <= 0:
            raise ValidationError(
                'El monto de la venta debe ser mayor que 0.'
            )

        return monto

    def clean_imagen_boleta(self):
        imagen = self.cleaned_data.get('imagen_boleta')

        if not imagen:
            return imagen

        if imagen.size > 5 * 1024 * 1024:
            raise ValidationError(
                'La imagen no puede superar los 5 MB.'
            )
        
        tipos_permitidos = [
            'image/jpeg',
            'image/png',
        ]

        if imagen.content_type not in tipos_permitidos:
            raise ValidationError(
                'La boleta debe ser una imagen JPG o PNG.'
            )

        from PIL import Image, UnidentifiedImageError

        try:
            imagen_pillow = Image.open(imagen)

            formato = imagen_pillow.format

            if formato not in ['JPEG', 'PNG']:
                raise ValidationError(
                    'El archivo debe ser una imagen JPG o PNG válida.'
                )

            imagen_pillow.verify()

        except (UnidentifiedImageError, OSError, ValueError):
            raise ValidationError(
                'El archivo seleccionado no es una imagen válida.'
            )

        finally:
            imagen.seek(0)

        return imagen

class PedidoForm(forms.ModelForm):

    class Meta:
        model = Pedido
        fields = [
            'descripcion',
            'observaciones',
        ]

        widgets = {
            'descripcion': forms.Textarea(
                attrs={
                    'rows': 4,
                    'placeholder': 'Describe el pedido'
                }
            ),
            'observaciones': forms.Textarea(
                attrs={
                    'rows': 3,
                    'placeholder': 'Observaciones opcionales'
                }
            ),
        }

    def clean_descripcion(self):
        descripcion = self.cleaned_data['descripcion'].strip()

        if len(descripcion) < 3:
            raise ValidationError(
                'Debes ingresar una descripción válida para el pedido.'
            )

        return descripcion

class CrearUsuarioForm(UserCreationForm):

    ROL_CHOICES = [
        ('Cliente', 'Cliente'),
        ('Empleado', 'Empleado'),
        ('Administrador', 'Administrador'),
    ]

    first_name = forms.CharField(
        max_length=150,
        label='Nombre'
    )

    last_name = forms.CharField(
        max_length=150,
        label='Apellido'
    )

    email = forms.EmailField(
        required=True,
        label='Correo electrónico'
    )

    rol = forms.ChoiceField(
        choices=ROL_CHOICES,
        label='Rol'
    )

    class Meta:
        model = User

        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'rol',
            'password1',
            'password2',
        ]

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                'Ya existe un usuario registrado con este correo.'
            )

        return email

class RegistroClienteForm(UserCreationForm):

    first_name = forms.CharField(
        max_length=150,
        label='Nombre',
        required=True
    )

    last_name = forms.CharField(
        max_length=150,
        label='Apellido',
        required=True
    )

    email = forms.EmailField(
        label='Correo electrónico',
        required=True
    )

    class Meta:
        model = User

        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'password1',
            'password2',
        ]

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                'Ya existe una cuenta asociada a este correo electrónico.'
            )

        return email

# ... (mantener formularios anteriores)

class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ['puntuacion', 'comentario']
        widgets = {
            'comentario': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': '¿Cómo podemos mejorar?'}),
            'puntuacion': forms.Select(attrs={'class': 'form-select'}),
        }