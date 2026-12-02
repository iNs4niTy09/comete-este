# gestion/views.py
import json
import logging
import os
import logging

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User, Group
from django.db.models import Sum, Avg, Count, F
from django.utils import timezone
from django.db import transaction
from django.conf import settings
from django.contrib.sites.shortcuts import get_current_site
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.template.loader import render_to_string
from django.core.mail import EmailMessage

logger = logging.getLogger(__name__)

def inicio(request):
    return render(request, 'gestion/inicio.html')

def _get_token_generator():
    try:
        from .tokens import account_activation_token
        return account_activation_token
    except Exception:
        class Dummy:
            def make_token(self, u): return "dev-token"
            def check_token(self, u, t): return True # En dev permitimos activar sin token real
        return Dummy()

def _get_roles_decorator():
    try:
        from .decorators import roles_permitidos
        return roles_permitidos
    except Exception:
        def dummy(*args, **kwargs):
            def wrapper(view_func): return view_func
            return wrapper
        return dummy

roles_permitidos = _get_roles_decorator()

def registro_cliente(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    from .forms import RegistroClienteForm

    if request.method == 'POST':
        form = RegistroClienteForm(request.POST)

        if form.is_valid():
            usuario = form.save(commit=False)
            usuario.is_active = False
            usuario.save()

            grupo, _ = Group.objects.get_or_create(
                name='Cliente'
            )
            usuario.groups.add(grupo)

            token_gen = _get_token_generator()

            message = render_to_string(
                'gestion/email_activacion.html',
                {
                    'user': usuario,
                    'domain': request.get_host(),
                    'protocol': (
                        'https'
                        if request.is_secure()
                        else 'http'
                    ),
                    'uid': urlsafe_base64_encode(
                        force_bytes(usuario.pk)
                    ),
                    'token': token_gen.make_token(usuario),
                }
            )

            nombre = (
                usuario.get_full_name()
                or usuario.username
            )

            try:
                resultado = enviar_correo_brevo(
                    destinatario=usuario.email,
                    nombre_destinatario=nombre,
                    asunto='Activa tu cuenta en COMETE ESTE',
                    contenido=message,
                )

                logger.info(
                    'Correo de activación aceptado por Brevo: %s',
                    resultado.get('messageId', 'sin messageId')
                )

                return render(
                    request,
                    'gestion/registro_pendiente.html',
                    {'email': usuario.email}
                )

            except Exception:
                logger.exception(
                    'Error enviando correo mediante Brevo'
                )

                messages.warning(
                    request,
                    'La cuenta fue creada, pero no pudimos confirmar '
                    'el envío del correo. Revisa tu bandeja de entrada '
                    'y la carpeta de spam antes de intentarlo nuevamente.'
                )

                return render(
                    request,
                    'gestion/registro_pendiente.html',
                    {'email': usuario.email}
                )

    else:
        form = RegistroClienteForm()

    return render(
        request,
        'gestion/registro_cliente.html',
        {'form': form}
    )

def activar_cuenta(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        usuario = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        usuario = None

    token_gen = _get_token_generator()
    if usuario is not None and token_gen.check_token(usuario, token):
        usuario.is_active = True
        usuario.save()
        messages.success(request, '¡Cuenta activada! Ya puedes iniciar sesión.')
        return redirect('login')
    else:
        return render(request, 'gestion/activacion_invalida.html')

@login_required
def dashboard(request):
    rol = 'Sin rol'
    if request.user.is_superuser or request.user.groups.filter(name='Administrador').exists(): rol = 'Administrador'
    elif request.user.groups.filter(name='Empleado').exists(): rol = 'Empleado'
    elif request.user.groups.filter(name='Cliente').exists(): rol = 'Cliente'

    context = {'rol': rol}
    if rol in ['Administrador', 'Empleado']:
        hoy = timezone.now().date()
        try:
            from .models import Venta, Ingrediente, Reserva, Pedido
            context['ventas_hoy'] = Venta.objects.filter(fecha__date=hoy).aggregate(total=Sum('monto'))['total'] or 0
            context['stock_critico'] = Ingrediente.objects.filter(cantidad__lte=F('stock_minimo'), activo=True).count()
            context['reservas_hoy'] = Reserva.objects.filter(fecha=hoy, estado='pendiente').count()
            context['pedidos_activos'] = Pedido.objects.filter(estado__in=['pendiente', 'preparacion']).count()
        except Exception: pass
    return render(request, 'gestion/dashboard.html', context)

@roles_permitidos('Administrador', 'Empleado')
def gestionar_reservas(request):
    from .models import Reserva
    return render(request, 'gestion/gestionar_reservas.html', {'reservas': Reserva.objects.select_related('cliente', 'mesa').all()})

@roles_permitidos('Cliente')
def crear_reserva(request):
    from .forms import ReservaForm
    if request.method == 'POST':
        form = ReservaForm(request.POST)
        if form.is_valid():
            r = form.save(commit=False); r.cliente = request.user; r.estado = 'pendiente'; r.save()
            messages.success(request, 'Reserva registrada.'); return redirect('dashboard')
    else: form = ReservaForm()
    return render(request, 'gestion/crear_reserva.html', {'form': form})

@roles_permitidos('Cliente')
def mis_reservas(request):
    from .models import Reserva
    return render(request, 'gestion/mis_reservas.html', {'reservas': Reserva.objects.filter(cliente=request.user).select_related('mesa').order_by('fecha', 'hora')})

@roles_permitidos('Cliente')
def cancelar_reserva(request, reserva_id):
    from .models import Reserva, RegistroAuditoria

    reserva = get_object_or_404(
        Reserva,
        id=reserva_id,
        cliente=request.user
    )

    if request.method == 'POST':

        if reserva.estado not in ['pendiente', 'confirmada']:
            messages.error(
                request,
                'Esta reserva ya no se puede cancelar.'
            )
            return redirect('mis_reservas')

        estado_anterior = reserva.estado
        reserva.estado = 'cancelada'
        reserva.save(update_fields=['estado', 'actualizada_en'])

        RegistroAuditoria.objects.create(
            usuario=request.user,
            accion='reserva',
            objeto_id=reserva.id,
            descripcion=(
                f'Reserva cancelada por el cliente. '
                f'Estado anterior: {estado_anterior}.'
            )
        )

        messages.success(
            request,
            'La reserva fue cancelada correctamente.'
        )

        return redirect('mis_reservas')

    return render(
        request,
        'gestion/cancelar_reserva.html',
        {'reserva': reserva}
    )

@roles_permitidos('Administrador', 'Empleado')
def cambiar_estado_reserva(request, reserva_id, nuevo_estado):
    from .models import Reserva, RegistroAuditoria
    r = get_object_or_404(Reserva, id=reserva_id)
    if request.method == 'POST':
        ant = r.estado; r.estado = nuevo_estado; r.save()
        RegistroAuditoria.objects.create(usuario=request.user, accion='reserva', objeto_id=r.id, descripcion=f'Estado {ant} -> {nuevo_estado}')
        messages.success(request, 'Actualizado.')
    return redirect('gestionar_reservas')

@roles_permitidos('Administrador')
def gestionar_mesas(request):
    from .models import Mesa
    return render(request, 'gestion/gestionar_mesas.html', {'mesas': Mesa.objects.all()})

@roles_permitidos('Administrador')
def crear_mesa(request):
    from .forms import MesaForm
    if request.method == 'POST':
        form = MesaForm(request.POST)
        if form.is_valid(): form.save(); messages.success(request, 'Mesa creada.'); return redirect('gestionar_mesas')
    else: form = MesaForm()
    return render(request, 'gestion/crear_mesa.html', {'form': form})

@roles_permitidos('Administrador')
def editar_mesa(request, mesa_id):
    from .models import Mesa
    from .forms import MesaForm
    m = get_object_or_404(Mesa, id=mesa_id)
    if request.method == 'POST':
        form = MesaForm(request.POST, instance=m)
        if form.is_valid(): form.save(); messages.success(request, 'Mesa actualizada.'); return redirect('gestionar_mesas')
    else: form = MesaForm(instance=m)
    return render(request, 'gestion/editar_mesa.html', {'form': form, 'mesa': m})

@roles_permitidos('Administrador')
def gestionar_usuarios(request):
    return render(request, 'gestion/gestionar_usuarios.html', {'usuarios': User.objects.prefetch_related('groups').all().order_by('username')})

@roles_permitidos('Administrador')
def crear_usuario(request):
    from .forms import CrearUsuarioForm
    if request.method == 'POST':
        form = CrearUsuarioForm(request.POST)
        if form.is_valid():
            u = form.save()
            grupo, _ = Group.objects.get_or_create(name=form.cleaned_data['rol'])
            u.groups.add(grupo)
            messages.success(request, f'Usuario {u.username} creado.'); return redirect('gestionar_usuarios')
    else: form = CrearUsuarioForm()
    return render(request, 'gestion/crear_usuario.html', {'form': form})

@roles_permitidos('Administrador')
def editar_usuario(request, usuario_id):
    from .forms import UsuarioRolForm
    u = get_object_or_404(User, id=usuario_id)
    if u.is_superuser: messages.error(request, 'No se puede editar superusuario.'); return redirect('gestionar_usuarios')
    g = u.groups.first()
    if request.method == 'POST':
        form = UsuarioRolForm(request.POST)
        if form.is_valid():
            rol_n = form.cleaned_data['rol']
            if (g.name if g else None) != rol_n:
                grupo, _ = Group.objects.get_or_create(name=rol_n)
                u.groups.clear(); u.groups.add(grupo)
                messages.success(request, f'Rol actualizado a {rol_n}.')
            return redirect('gestionar_usuarios')
    else: form = UsuarioRolForm(initial={'rol': g.name if g else 'Cliente'})
    return render(request, 'gestion/editar_usuario.html', {'form': form, 'usuario_editado': u})

@roles_permitidos('Administrador', 'Empleado')
def gestionar_inventario(request):
    from .models import Ingrediente

    es_administrador = (
        request.user.is_superuser
        or request.user.groups.filter(name='Administrador').exists()
    )

    ingredientes = Ingrediente.objects.all()

    return render(
        request,
        'gestion/gestionar_inventario.html',
        {
            'ingredientes': ingredientes,
            'es_administrador': es_administrador,
        }
    )

@roles_permitidos('Administrador')
def crear_ingrediente(request):
    from .forms import IngredienteForm
    if request.method == 'POST':
        form = IngredienteForm(request.POST)
        if form.is_valid(): form.save(); messages.success(request, 'Ingrediente creado.'); return redirect('gestionar_inventario')
    else: form = IngredienteForm()
    return render(request, 'gestion/crear_ingrediente.html', {'form': form})

@roles_permitidos('Administrador')
def editar_ingrediente(request, ingrediente_id):
    from .models import Ingrediente
    from .forms import IngredienteForm
    i = get_object_or_404(Ingrediente, id=ingrediente_id)
    if request.method == 'POST':
        form = IngredienteForm(request.POST, instance=i)
        if form.is_valid(): form.save(); messages.success(request, 'Actualizado.'); return redirect('gestionar_inventario')
    else: form = IngredienteForm(instance=i)
    return render(request, 'gestion/editar_ingrediente.html', {'form': form, 'ingrediente': i})

@roles_permitidos('Administrador', 'Empleado')
def registrar_venta(request):
    from .forms import VentaForm
    from .models import RegistroAuditoria
    if request.method == 'POST':
        form = VentaForm(request.POST, request.FILES)
        if form.is_valid():
            v = form.save(commit=False); v.registrada_por = request.user; v.save()
            RegistroAuditoria.objects.create(usuario=request.user, accion='venta', objeto_id=v.id, descripcion=f'Venta ${v.monto}')
            messages.success(request, 'Venta registrada.'); return redirect('listar_ventas')
    else: form = VentaForm()
    return render(request, 'gestion/registrar_venta.html', {'form': form})

@roles_permitidos('Administrador', 'Empleado')
def listar_ventas(request):
    from .models import Venta
    return render(request, 'gestion/listar_ventas.html', {'ventas': Venta.objects.select_related('registrada_por').all()})

@roles_permitidos('Administrador')
def reporte_ventas(request):
    from .models import Venta
    ventas = Venta.objects.all()
    f_desde = request.GET.get('fecha_desde'); f_hasta = request.GET.get('fecha_hasta')
    if f_desde and f_hasta:
        if f_desde <= f_hasta: ventas = ventas.filter(fecha__date__range=[f_desde, f_hasta])
        else: messages.error(request, 'Rango de fechas inválido.')
    elif f_desde: ventas = ventas.filter(fecha__date__gte=f_desde)
    elif f_hasta: ventas = ventas.filter(fecha__date__lte=f_hasta)
    resumen = ventas.aggregate(total_ventas=Count('id'), monto_total=Sum('monto'), promedio_venta=Avg('monto'))
    por_metodo = ventas.values('metodo_pago').annotate(cantidad=Count('id'), total=Sum('monto')).order_by('metodo_pago')
    return render(request, 'gestion/reporte_ventas.html', {'ventas': ventas, 'resumen': resumen, 'por_metodo': por_metodo, 'fecha_desde': f_desde, 'fecha_hasta': f_hasta})

@roles_permitidos('Cliente')
def crear_pedido(request):
    from .forms import PedidoForm
    if request.method == 'POST':
        form = PedidoForm(request.POST)
        if form.is_valid():
            p = form.save(commit=False); p.cliente = request.user; p.estado = 'pendiente'; p.save()
            messages.success(request, 'Pedido realizado.'); return redirect('mis_pedidos')
    else: form = PedidoForm()
    return render(request, 'gestion/crear_pedido.html', {'form': form})

@roles_permitidos('Cliente')
def mis_pedidos(request):
    from .models import Pedido
    return render(request, 'gestion/mis_pedidos.html', {'pedidos': Pedido.objects.filter(cliente=request.user)})

@roles_permitidos('Administrador', 'Empleado')
def gestionar_pedidos(request):
    from .models import Pedido
    return render(request, 'gestion/gestionar_pedidos.html', {'pedidos': Pedido.objects.select_related('cliente').all()})

@roles_permitidos('Administrador', 'Empleado')
def cambiar_estado_pedido(request, pedido_id, nuevo_estado):
    from .models import Pedido, RegistroAuditoria
    p = get_object_or_404(Pedido, id=pedido_id)
    if request.method == 'POST':
        ant = p.estado; p.estado = nuevo_estado; p.save()
        RegistroAuditoria.objects.create(usuario=request.user, accion='pedido', objeto_id=p.id, descripcion=f'Estado {ant} -> {nuevo_estado}')
        messages.success(request, 'Actualizado.')
    return redirect('gestionar_pedidos')

@login_required
def enviar_feedback(request):
    try:
        from .forms import FeedbackForm
    except ImportError:
        messages.error(request, "Feedback no configurado (forms.py).")
        return redirect('dashboard')
    if request.method == 'POST':
        form = FeedbackForm(request.POST)
        if form.is_valid():
            fb = form.save(commit=False); fb.usuario = request.user; fb.save()
            messages.success(request, '¡Gracias por tu opinión!'); return redirect('dashboard')
    else: form = FeedbackForm()
    return render(request, 'gestion/enviar_feedback.html', {'form': form})

def ver_menu(request):
    return render(request, 'gestion/menu.html')

@roles_permitidos('Administrador')
def cambiar_estado_usuario(request, usuario_id):
    from .models import RegistroAuditoria

    usuario = get_object_or_404(User, id=usuario_id)

    if request.method != 'POST':
        return redirect('gestionar_usuarios')

    if usuario.is_superuser:
        messages.error(
            request,
            'No se puede modificar el estado de un superusuario.'
        )
        return redirect('gestionar_usuarios')

    if usuario == request.user:
        messages.error(
            request,
            'No puedes desactivar tu propia cuenta.'
        )
        return redirect('gestionar_usuarios')

    usuario.is_active = not usuario.is_active
    usuario.save(update_fields=['is_active'])

    estado = 'activado' if usuario.is_active else 'desactivado'

    RegistroAuditoria.objects.create(
        usuario=request.user,
        accion='usuario',
        objeto_id=usuario.id,
        descripcion=f'Usuario {usuario.username} {estado}.'
    )

    messages.success(
        request,
        f'Usuario {usuario.username} {estado} correctamente.'
    )

    return redirect('gestionar_usuarios')

def enviar_correo_brevo(
    destinatario,
    nombre_destinatario,
    asunto,
    contenido
):
    api_key = os.environ.get('BREVO_API_KEY')
    remitente = os.environ.get('BREVO_SENDER_EMAIL')

    if not api_key:
        raise ValueError(
            'No está configurada la variable BREVO_API_KEY.'
        )

    if not remitente:
        raise ValueError(
            'No está configurada la variable BREVO_SENDER_EMAIL.'
        )

    payload = {
        'sender': {
            'name': 'COMETE ESTE',
            'email': remitente,
        },
        'to': [
            {
                'email': destinatario,
                'name': nombre_destinatario,
            }
        ],
        'subject': asunto,
        'textContent': contenido,
    }

    solicitud = Request(
        'https://api.brevo.com/v3/smtp/email',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'accept': 'application/json',
            'api-key': api_key,
            'content-type': 'application/json',
        },
        method='POST',
    )

    try:
        with urlopen(solicitud, timeout=15) as respuesta:
            cuerpo = respuesta.read().decode('utf-8')

            if respuesta.status not in (200, 201, 202):
                raise RuntimeError(
                    f'Brevo devolvió HTTP {respuesta.status}: {cuerpo}'
                )

            return json.loads(cuerpo) if cuerpo else {}

    except HTTPError as error:
        detalle = error.read().decode('utf-8', errors='replace')

        raise RuntimeError(
            f'Brevo devolvió HTTP {error.code}: {detalle}'
        ) from error

    except URLError as error:
        raise RuntimeError(
            f'No fue posible conectar con Brevo: {error.reason}'
        ) from error