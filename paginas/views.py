from django.views.generic import TemplateView

# Create your views here.
class VistaInicio(TemplateView):
    template_name = "inicio.html"

class VistaAcercaDe(TemplateView):
    template_name = "acerca_de.html"