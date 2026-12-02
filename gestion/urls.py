# gestion/urls.py
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('registro/', views.registro_cliente, name='registro_cliente'),
    path('activar/<slug:uidb64>/<slug:token>/', views.activar_cuenta, name='activar_cuenta'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('feedback/', views.enviar_feedback, name='enviar_feedback'),
    path('reservas/nueva/', views.crear_reserva, name='crear_reserva'),
    path('reservas/gestion/', views.gestionar_reservas, name='gestionar_reservas'),
    path('reservas/mis-reservas/', views.mis_reservas, name='mis_reservas'),
    path('reservas/<int:reserva_id>/cancelar/', views.cancelar_reserva, name='cancelar_reserva'),
    path('reservas/<int:reserva_id>/estado/<str:nuevo_estado>/', views.cambiar_estado_reserva, name='cambiar_estado_reserva'),
    path('mesas/', views.gestionar_mesas, name='gestionar_mesas'),
    path('mesas/nueva/', views.crear_mesa, name='crear_mesa'),
    path('mesas/<int:mesa_id>/editar/', views.editar_mesa, name='editar_mesa'),
    path('usuarios/', views.gestionar_usuarios, name='gestionar_usuarios'),
    path('usuarios/nuevo/', views.crear_usuario, name='crear_usuario'),
    path('usuarios/<int:usuario_id>/editar/', views.editar_usuario, name='editar_usuario'),
    path('inventario/', views.gestionar_inventario, name='gestionar_inventario'),
    path('inventario/nuevo/', views.crear_ingrediente, name='crear_ingrediente'),
    path('inventario/<int:ingrediente_id>/editar/', views.editar_ingrediente, name='editar_ingrediente'),
    path('ventas/', views.listar_ventas, name='listar_ventas'),
    path('ventas/nueva/', views.registrar_venta, name='registrar_venta'),
    path('ventas/reportes/', views.reporte_ventas, name='reporte_ventas'),
    path('pedidos/nuevo/', views.crear_pedido, name='crear_pedido'),
    path('pedidos/mis-pedidos/', views.mis_pedidos, name='mis_pedidos'),
    path('pedidos/gestion/', views.gestionar_pedidos, name='gestionar_pedidos'),
    path('pedidos/<int:pedido_id>/estado/<str:nuevo_estado>/', views.cambiar_estado_pedido, name='cambiar_estado_pedido'),
    path('menu/', views.ver_menu, name='ver_menu'),
    path('usuarios/<int:usuario_id>/estado/', views.cambiar_estado_usuario, name='cambiar_estado_usuario'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)