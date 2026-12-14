from django.core.cache import cache
from django.contrib.auth.models import Group, Permission
import io
import os
import shutil
import tempfile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils.http import urlencode
from .models import Libro, Resena

# Create your tests here.
class PruebasLibros(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lectora = get_user_model().objects.create_user(
            username="lectora", email="lectora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00"
        )
        cls.resena = Resena.objects.create(
            libro=cls.libro,
            autor=cls.lectora,
            calificacion=5,
            comentario="Una obra maestra.",
        )

    def test_libro(self):
        self.assertEqual(str(self.libro), "Pedro Páramo")
        self.assertEqual(self.libro.autor, "Juan Rulfo")
        self.assertEqual(str(self.libro.precio), "189.00")
        self.assertEqual(self.libro.calificacion_promedio(), 5)

    def test_lista_libros(self):
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Pedro Páramo")
        self.assertTemplateUsed(respuesta, "libros/lista_libros.html")

    def test_detalle_libro(self):
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Juan Rulfo")
        self.assertContains(respuesta, "Una obra maestra.")
        self.assertContains(respuesta, "Inicia sesión")
        self.assertTemplateUsed(respuesta, "libros/detalle_libro.html")

    def test_libro_inexistente(self):
        respuesta = self.client.get("/libros/12345678-1234-1234-1234-123456789012/")
        self.assertEqual(respuesta.status_code, 404)


class PruebasResenas(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lector = get_user_model().objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.url = reverse("nueva_resena", args=[cls.libro.pk])
        cls.datos = {"calificacion": "4", "comentario": "Breve y extraña."}

    def test_sin_sesion_redirige_al_login(self):
        respuesta = self.client.post(self.url, self.datos)
        url_login = f"{reverse('account_login')}?{urlencode({'next': self.url})}"
        self.assertRedirects(respuesta, url_login)
        self.assertEqual(Resena.objects.count(), 0)

    def test_publicar_resena(self):
        self.client.force_login(self.lector)
        respuesta = self.client.post(self.url, self.datos)
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        resena = Resena.objects.get()
        self.assertEqual(resena.autor, self.lector)
        self.assertEqual(resena.libro, self.libro)
        self.assertEqual(resena.calificacion, 4)

    def test_solo_una_resena_por_lector(self):
        self.client.force_login(self.lector)
        self.client.post(self.url, self.datos)
        respuesta = self.client.post(self.url, self.datos)
        self.assertContains(respuesta, "Ya escribiste una reseña de este libro.")
        self.assertContains(respuesta, "(1 reseña)")
        self.assertEqual(Resena.objects.count(), 1)

    def test_get_no_permitido(self):
        self.client.force_login(self.lector)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 405)

    def test_restriccion_db_integrity_error(self):
        Resena.objects.create(
            libro=self.libro, autor=self.lector, calificacion=4, comentario="Primera."
        )
        with self.assertRaises(IntegrityError):
            Resena.objects.create(
                libro=self.libro, autor=self.lector, calificacion=5, comentario="Segunda."
            )

MEDIA_DE_PRUEBA = tempfile.mkdtemp()

def imagen_de_prueba(nombre="portada.jpg"):
    archivo = io.BytesIO()
    Image.new("RGB", (40, 60), "brown").save(archivo, "JPEG")
    return SimpleUploadedFile(nombre, archivo.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=MEDIA_DE_PRUEBA)
class PruebasPortadas(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.empleada = Usuario.objects.create_user(
            username="empleada", 
            email="empleada@ejemplo.mx", 
            password="Clave-segura-2026"
        )
        catalogo = Group.objects.create(name="Catálogo")
        catalogo.permissions.add(Permission.objects.get(codename="add_libro"))
        cls.empleada.groups.add(catalogo)
        cls.lector = Usuario.objects.create_user(
            username="lector", 
            email="lector@ejemplo.mx", 
            password="Clave-segura-2026"
        )
        cls.url = reverse("nuevo_libro")
        cls.datos = {
            "titulo": "Balún Canán",
            "autor": "Rosario Castellanos",
            "precio": "199.00",
        }

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_DE_PRUEBA, ignore_errors=True)

    def test_solo_el_personal_agrega_libros(self):
        self.client.force_login(self.lector)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 403)

    def test_agregar_libro_con_portada(self):
        self.client.force_login(self.empleada)
        respuesta = self.client.post(
            self.url, {**self.datos, "portada": imagen_de_prueba()}
        )
        libro = Libro.objects.get(titulo="Balún Canán")
        self.assertRedirects(respuesta, libro.get_absolute_url())
        self.assertTrue(libro.portada.name.startswith("portadas/"))
        respuesta = self.client.get(libro.get_absolute_url())
        self.assertContains(respuesta, libro.portada.url)

    def test_rechaza_archivo_que_no_es_imagen(self):
        self.client.force_login(self.empleada)
        falsa = SimpleUploadedFile(
            "falsa.jpg", b"esto no es una imagen", content_type="image/jpeg"
        )
        respuesta = self.client.post(self.url, {**self.datos, "portada": falsa})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Libro.objects.exists())

    def test_rechaza_portada_muy_grande(self):
        self.client.force_login(self.empleada)
        archivo = io.BytesIO()
        ruido = Image.frombytes("RGB", (1000, 1000), os.urandom(1000 * 1000 * 3))
        ruido.save(archivo, "PNG")
        grande = SimpleUploadedFile(
            "grande.png", archivo.getvalue(), content_type="image/png"
        )
        respuesta = self.client.post(self.url, {**self.datos, "portada": grande})
        self.assertContains(respuesta, "La portada no puede pesar más de 2 MB.")

class PruebasPermisos(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.autora = Usuario.objects.create_user(
            username="autora", email="autora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.otro = Usuario.objects.create_user(
            username="otro", email="otro@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.moderadora = Usuario.objects.create_user(
            username="moderadora",
            email="moderadora@ejemplo.mx",
            password="Clave-segura-2026",
        )
        cls.moderadora.user_permissions.add(
            Permission.objects.get(codename="moderar_resenas")
        )
        cls.catalogo = Usuario.objects.create_user(
            username="catalogo",
            email="catalogo@ejemplo.mx",
            password="Clave-segura-2026",
        )
        cls.catalogo.user_permissions.add(
            Permission.objects.get(codename="change_libro"),
            Permission.objects.get(codename="delete_libro"),
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.resena = Resena.objects.create(
            libro=cls.libro,
            autor=cls.autora,
            calificacion=4,
            comentario="Breve y extraña.",
        )
        cls.url_eliminar = reverse("eliminar_resena", args=[cls.resena.pk])
        cls.url_editar = reverse("editar_resena", args=[cls.resena.pk])

    def test_anonimo_va_al_login(self):
        respuesta = self.client.get(reverse("nuevo_libro"))
        url_login = f"{reverse('account_login')}?{urlencode({'next': reverse('nuevo_libro')})}"
        self.assertRedirects(respuesta, url_login)

    def test_permiso_propio(self):
        self.assertTrue(self.moderadora.has_perm("libros.moderar_resenas"))
        self.assertFalse(self.otro.has_perm("libros.moderar_resenas"))

    def test_otro_lector_no_ve_ni_puede_eliminar(self):
        self.client.force_login(self.otro)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertNotContains(respuesta, self.url_eliminar)
        respuesta = self.client.post(self.url_eliminar)
        self.assertEqual(respuesta.status_code, 403)
        self.assertTemplateUsed(respuesta, "403.html")
        self.assertTrue(Resena.objects.exists())

    def test_la_autora_elimina_su_resena(self):
        self.client.force_login(self.autora)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, self.url_eliminar)
        respuesta = self.client.post(self.url_eliminar, follow=True)
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        self.assertContains(respuesta, "Se eliminó la reseña.")
        self.assertFalse(Resena.objects.exists())

    def test_la_moderadora_elimina_cualquier_resena(self):
        self.client.force_login(self.moderadora)
        respuesta = self.client.get(self.url_eliminar)
        self.assertContains(respuesta, "Breve y extraña.")
        self.client.post(self.url_eliminar)
        self.assertFalse(Resena.objects.exists())

    def test_autora_edita_su_resena(self):
        self.client.force_login(self.autora)
        respuesta = self.client.post(
            self.url_editar, {"calificacion": "5", "comentario": "Excelente."}
        )
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.calificacion, 5)
        self.assertEqual(self.resena.comentario, "Excelente.")

    def test_moderadora_no_puede_editar_resena(self):
        self.client.force_login(self.moderadora)
        respuesta = self.client.get(self.url_editar)
        self.assertEqual(respuesta.status_code, 403)

    def test_otro_lector_no_puede_editar_resena(self):
        self.client.force_login(self.otro)
        respuesta = self.client.get(self.url_editar)
        self.assertEqual(respuesta.status_code, 403)

    def test_editar_y_eliminar_libro_con_permisos(self):
        self.client.force_login(self.otro)
        self.assertEqual(
            self.client.get(reverse("editar_libro", args=[self.libro.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("eliminar_libro", args=[self.libro.pk])).status_code,
            403,
        )
        self.client.force_login(self.catalogo)
        respuesta = self.client.post(
            reverse("editar_libro", args=[self.libro.pk]),
            {"titulo": "Aura (edición)", "autor": "Carlos Fuentes", "precio": "169.00"},
        )
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        respuesta = self.client.post(
            reverse("eliminar_libro", args=[self.libro.pk]), follow=True
        )
        self.assertRedirects(respuesta, reverse("lista_libros"))
        self.assertFalse(Libro.objects.exists())

class PruebasBusqueda(TestCase):
    @classmethod
    def setUpTestData(cls):
        Libro.objects.create(
            titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00"
        )
        Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        Libro.objects.create(
            titulo="El laberinto de la soledad", autor="Octavio Paz", precio="249.00"
        )
        cls.url = reverse("busqueda")

    def buscar(self, consulta, **extra):
        return self.client.get(self.url, {"q": consulta, **extra})

    def test_por_titulo_sin_acentos_ni_mayusculas(self):
        respuesta = self.buscar("PARAMO")
        self.assertContains(respuesta, "Pedro Páramo")
        self.assertNotContains(respuesta, "Aura")

    def test_por_autor(self):
        respuesta = self.buscar("fuentes")
        self.assertContains(respuesta, "Aura")
        self.assertNotContains(respuesta, "Pedro Páramo")

    def test_sin_resultados(self):
        respuesta = self.buscar("Cervantes")
        self.assertContains(respuesta, "No encontramos libros con «Cervantes»")

    def test_consulta_vacia(self):
        respuesta = self.buscar("   ")
        self.assertContains(respuesta, "Escribe parte del título o del autor")
        self.assertEqual(len(respuesta.context["libros"]), 0)

    def test_la_consulta_se_escapa(self):
        respuesta = self.buscar("<b>hola</b>")
        self.assertContains(respuesta, "&lt;b&gt;hola&lt;/b&gt;")
        self.assertNotContains(respuesta, "<b>hola</b>")

    def test_precio_maximo_opcional(self):
        respuesta = self.buscar("a", max="170")
        self.assertContains(respuesta, "Aura")
        self.assertNotContains(respuesta, "Pedro Páramo")
        self.assertNotContains(respuesta, "El laberinto de la soledad")

    def test_paginacion_conserva_consulta(self):
        for i in range(12):
            Libro.objects.create(
                titulo=f"Libro prueba {i}", autor="Autor", precio="100.00"
            )
        respuesta = self.buscar("Libro prueba", page=2)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Página 2 de 2")
        self.assertContains(respuesta, "q=Libro%20prueba")

class PruebasRendimiento(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.libro = Libro.objects.create(
            titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00"
        )
        for n in range(5):
            lector = Usuario.objects.create_user(
                username=f"lector{n}",
                email=f"lector{n}@ejemplo.mx",
                password="Clave-segura-2026",
            )
            Resena.objects.create(
                libro=cls.libro, autor=lector, calificacion=4, comentario="Muy bueno."
            )

        cls.empleada = Usuario.objects.create_user(
            username="empleada_cache",
            email="empleada_cache@ejemplo.mx",
            password="Clave-segura-2026",
        )
        cls.empleada.user_permissions.add(Permission.objects.get(codename="add_libro"))

        cls.lector_nuevo = Usuario.objects.create_user(
            username="lector_cache",
            email="lector_cache@ejemplo.mx",
            password="Clave-segura-2026",
        )

    def setUp(self):
        cache.clear()

    def test_detalle_con_consultas_fijas(self):
        with self.assertNumQueries(3):
            respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, "lector4")

    def test_lista_con_promedio_en_una_consulta(self):
        with self.assertNumQueries(1):
            respuesta = self.client.get(reverse("lista_libros"))
        self.assertContains(respuesta, "★ 4.0")

    def test_la_lista_sale_de_la_cache(self):
        self.client.get(reverse("lista_libros"))
        Libro.objects.create(titulo="Aura", autor="Carlos Fuentes", precio="159.00")
        with self.assertNumQueries(0):
            respuesta = self.client.get(reverse("lista_libros"))
        self.assertNotContains(respuesta, "Aura")
        cache.clear()
        self.assertContains(self.client.get(reverse("lista_libros")), "Aura")

    def test_busqueda_con_estrellas_y_consultas_fijas(self):
        # 2 consultas porque VistaBusqueda tiene paginate_by = 10 (COUNT + SELECT con annotate)
        with self.assertNumQueries(2):
            respuesta = self.client.get(reverse("busqueda"), {"q": "paramo"})
        self.assertContains(respuesta, "Pedro Páramo")
        self.assertContains(respuesta, "★ 4.0")

    def test_crear_libro_borra_cache_de_la_lista(self):
        self.client.get(reverse("lista_libros"))
        self.client.force_login(self.empleada)
        self.client.post(
            reverse("nuevo_libro"),
            {"titulo": "El llano en llamas", "autor": "Juan Rulfo", "precio": "175.00"},
        )
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertContains(respuesta, "El llano en llamas")

    def test_crear_resena_borra_cache_de_la_lista(self):
        self.client.get(reverse("lista_libros"))
        self.client.force_login(self.lector_nuevo)
        self.client.post(
            reverse("nueva_resena", args=[self.libro.pk]),
            {"calificacion": "5", "comentario": "Excelente."},
        )
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertContains(respuesta, "★ 4.2")