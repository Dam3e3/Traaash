# GameShop - versión inicial funcional

Tienda web de consolas, mandos y accesorios gamer, actuales y retro.

## Requisitos
- Python 3.10 o superior
- Git (opcional para ejecutar localmente)

## Instalación en Windows (PowerShell)
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Preparar base de datos
La primera ejecución de `app.py` crea las tablas automáticamente.
Para cargar categorías, plataformas y productos de demostración:
```powershell
Get-Content database/seed.sql | sqlite3 database/gameshop.db
```
Si no tienes el comando `sqlite3`, abre Python y ejecuta:
```powershell
py
```
```python
import sqlite3
db = sqlite3.connect("database/gameshop.db")
db.executescript(open("database/seed.sql", encoding="utf-8").read())
db.commit()
db.close()
exit()
```

## Crear administrador
PowerShell:
```powershell
$env:ADMIN_EMAIL="admin@gameshop.local"
$env:ADMIN_PASSWORD="CambiaEstaClave123!"
flask --app app create-admin
```
Usa una contraseña propia y no compartas estas credenciales.

## Ejecutar
```powershell
py app.py
```
Abre http://127.0.0.1:5000

## Funciones incluidas
- Registro e inicio/cierre de sesión
- Catálogo, búsqueda y filtro por categoría
- Detalle de producto y compatibilidad
- Carrito guardado en sesión
- Pedidos contraentrega y descuento de inventario en transacción
- Panel de administración para crear, editar y retirar productos
- Actualización del estado de pedidos

## Nota
Esta es una base inicial para desarrollo y pruebas. Antes de publicar en internet hay que configurar una clave secreta segura, protección CSRF, validaciones adicionales, copias de seguridad y despliegue seguro.
