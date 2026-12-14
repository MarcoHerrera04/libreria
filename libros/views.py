# libros/views.py
from django.core.cache import cache
from django.core.cache.utils import make_template_fragment_key
from django.db.models import Avg, Count, Q
from decimal import Decimal, InvalidOperation
from django.db.models import Q
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)
from .forms import FormularioResena
from .models import Libro, Resena

def datos_de_resenas(libro):
    return {
        "resenas": libro.resenas.select_related("autor"),
        "estadisticas": libro.resenas.aggregate(
            promedio=Avg("calificacion"), total=Count("id")
        ),
    }

def limpiar_cache_lista():
    cache.delete(make_template_fragment_key("lista_libros"))

# Create your views here.
class VistaListaLibros(ListView):
    queryset = Libro.objects.order_by("titulo").annotate(promedio=Avg("resenas__calificacion"))
    context_object_name = "libros"
    template_name = "libros/lista_libros.html"


class VistaDetalleLibro(DetailView):
    model = Libro
    context_object_name = "libro"
    template_name = "libros/detalle_libro.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["ya_reseno"] = (
            self.request.user.is_authenticated
            and self.object.resenas.filter(autor=self.request.user).exists()
        )
        context["ya_compro"] = (
            self.request.user.is_authenticated
            and self.object.ordenes.filter(
                comprador=self.request.user, estado="pagada"
            ).exists()
        )
        context["form"] = FormularioResena()
        context.update(datos_de_resenas(self.object))
        return context


class VistaNuevaResena(LoginRequiredMixin, CreateView):
    model = Resena
    form_class = FormularioResena
    template_name = "libros/detalle_libro.html"
    http_method_names = ["post"]

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.libro = get_object_or_404(Libro, pk=kwargs["pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["libro"] = self.libro
        context.update(datos_de_resenas(self.libro))
        return context

    def form_valid(self, form):
        if self.libro.resenas.filter(autor=self.request.user).exists():
            form.add_error(None, "Ya escribiste una reseña de este libro.")
            return self.form_invalid(form)
        form.instance.libro = self.libro
        form.instance.autor = self.request.user
        respuesta = super().form_valid(form)
        limpiar_cache_lista()
        return respuesta


class VistaEditarResena(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Resena
    form_class = FormularioResena
    template_name = "libros/editar_resena.html"

    def test_func(self):
        return self.get_object().autor == self.request.user

class VistaNuevoLibro(PermissionRequiredMixin, CreateView):
    model = Libro
    fields = ["titulo", "autor", "precio", "portada"]
    template_name = "libros/nuevo_libro.html"
    permission_required = "libros.add_libro"

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        limpiar_cache_lista()
        return respuesta

class VistaEditarLibro(PermissionRequiredMixin, UpdateView):
    model = Libro
    fields = ["titulo", "autor", "precio", "portada"]
    template_name = "libros/editar_libro.html"
    permission_required = "libros.change_libro"


class VistaEliminarLibro(PermissionRequiredMixin, SuccessMessageMixin, DeleteView):
    model = Libro
    template_name = "libros/eliminar_libro.html"
    permission_required = "libros.delete_libro"
    success_url = reverse_lazy("lista_libros")
    success_message = "Se eliminó el libro."


class VistaEliminarResena(LoginRequiredMixin, UserPassesTestMixin, SuccessMessageMixin, DeleteView):
    model = Resena
    template_name = "libros/eliminar_resena.html"
    success_message = "Se eliminó la reseña."

    def test_func(self):
        usuario = self.request.user
        return self.get_object().autor == usuario or usuario.has_perm(
            "libros.moderar_resenas"
        )

    def get_success_url(self):
        return self.object.libro.get_absolute_url()

class VistaBusqueda(ListView):
    context_object_name = "libros"
    template_name = "libros/busqueda.html"
    paginate_by = 10

    def get_queryset(self):
        self.consulta = self.request.GET.get("q", "").strip()
        self.precio_max = self.request.GET.get("max", "").strip()

        if not self.consulta and not self.precio_max:
            return Libro.objects.none()

        qs = Libro.objects.all()
        if self.consulta:
            qs = qs.filter(
                Q(titulo__unaccent__icontains=self.consulta)
                | Q(autor__unaccent__icontains=self.consulta)
            )
        if self.precio_max:
            try:
                limite = Decimal(self.precio_max)
                qs = qs.filter(precio__lte=limite)
            except InvalidOperation:
                self.precio_max = ""
                if not self.consulta:
                    return Libro.objects.none()
        return qs.order_by("titulo").annotate(promedio=Avg("resenas__calificacion"))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["consulta"] = self.consulta
        context["precio_max"] = self.precio_max
        return context