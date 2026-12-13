# ordenes/admin.py
from django.contrib import admin
from .models import Orden

# Register your models here.
@admin.register(Orden)
class OrdenAdmin(admin.ModelAdmin):
    list_display = ["libro", "comprador", "precio", "estado", "creada"]
    list_filter = ["estado"]
    readonly_fields = ["sesion_stripe", "fecha_pago"]