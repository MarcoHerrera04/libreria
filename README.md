# Librería

Proyecto de la materia Desarrollo Web FullStack 2 (Django 5.2, PostgreSQL 18 y Docker).

## Arranque desde cero

1. Clona el repositorio y entra a la carpeta del proyecto:
   ```bash
   git clone https://github.com/MarcoHerrera04/libreria.git

2. Copia el archivo de ejemplo de variables de entorno:
cp .env.ejemplo .env

3. Genera una clave secreta y pégala en SECRET_KEY dentro de .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"

4. Agrega CLIEND_ID y SECRET de los proveedores sociales que quieras activar, y cambia PUERTO si deseas exponer el sitio en otro puerto distinto al 8000

5. Contruye y levanta los contenedores:
docker compose up -d --build

6. Aplica las migraciones y crea un superusuario:
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser

7. Ejecuta las pruebas para verificar que todo funciona:
docker compose exec web python manage.py test