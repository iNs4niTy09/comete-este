from django.contrib import admin
from .models import Mesa, Reserva, RegistroAuditoria


@admin.register(Mesa)
class MesaAdmin(admin.ModelAdmin):
    list_display = ('numero', 'capacidad', 'activa')
    list_filter = ('activa',)
    search_fields = ('numero',)


@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'cliente',
        'mesa',
        'fecha',
        'hora',
        'cantidad_personas',
        'estado'
    )

    list_filter = ('estado', 'fecha')
    search_fields = (
        'cliente__username',
        'cliente__first_name',
        'cliente__last_name'
    )

@admin.register(RegistroAuditoria)
class RegistroAuditoriaAdmin(admin.ModelAdmin):
    list_display = (
        'fecha',
        'usuario',
        'accion',
        'objeto_id',
        'descripcion',
    )

    list_filter = (
        'accion',
        'fecha',
    )

    search_fields = (
        'usuario__username',
        'descripcion',
    )

    readonly_fields = (
        'usuario',
        'accion',
        'descripcion',
        'objeto_id',
        'fecha',
    )
