from django.contrib import admin
from django.utils.html import format_html
from .models import Libro, Resena

# Register your models here.
class ResenaInline(admin.TabularInline):
    model = Resena
    extra = 0

@admin.register(Libro)
class LibroAdmin(admin.ModelAdmin):
    list_display = ["miniatura", "titulo", "autor", "precio"]
    inlines = [ResenaInline]

    @admin.display(description="Portada")
    def miniatura(self, obj):
        if obj.portada:
            return format_html('<img src="{}" width="30">', obj.portada.url)
        return "—"