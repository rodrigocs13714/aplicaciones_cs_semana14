# Agente de Scooters en Render

La página de chat y la API de FastAPI se publican juntas en un único **Web Service**. El navegador abre la página en `/` y envía las consultas a `/chat` en el mismo dominio. La configuración incluida usa Gemini de Google AI Studio.

## 1. Publicar la web

1. Descomprime el ZIP. En GitHub crea un repositorio **privado**, por ejemplo `agente-scooter`. Sube el **contenido** de la carpeta descomprimida con **Add file → Upload files** y confirma con **Commit changes**. Comprueba en GitHub que `render.yaml`, `main.py`, `requirements.txt`, `static/` y `datos/` aparecen en la raíz. El proyecto incluye los CSV del original con campos de contacto de clientes.
2. En [Google AI Studio](https://aistudio.google.com/apikey), pulsa **Create API key**, selecciona o crea tu proyecto y copia la clave. Guárdala para el siguiente paso. El acceso y la cuota de Gemini dependen del proyecto de Google.
3. En [Render Dashboard](https://dashboard.render.com/) selecciona **New → Blueprint**. Conecta GitHub, autoriza el acceso al repositorio y pulsa **Connect** junto a él. Ponle un nombre al Blueprint y elige la rama que contiene los archivos, normalmente `main`. La ruta del Blueprint es `render.yaml`.
4. En las variables que solicita Render, completa los dos campos siguientes. El usuario de la web es `admin`.

   | Variable | Valor |
   |---|---|
   | `GEMINI_API_KEY` | La clave copiada desde Google AI Studio. Se usa en el servidor. |
   | `APP_PASSWORD` | Una contraseña larga y propia para entrar a la web. Usa letras sin tildes, números y signos ASCII. |

5. Revisa que el servicio figure como **Free** y pulsa **Deploy Blueprint**. Cuando el **Web Service** muestre **Live**, abre la URL HTTPS que aparece en su panel. Si el navegador pide credenciales, ingresa `admin` y el valor de `APP_PASSWORD`. Para cambiar cualquiera de las dos claves después, abre el servicio, entra en **Environment**, edita el valor y guarda con despliegue.
6. Pulsa **¿Cuántos scooters están disponibles?**. Con los CSV originales y antes de registrar cambios debes obtener **5**. Luego prueba **Grafica los ingresos por método de pago**. El botón **Hablar** depende del soporte del navegador y el permiso del micrófono. La casilla **Respuesta en voz** permite activar o silenciar la lectura en español.

Si prefieres usar la terminal para el primer paso, crea el repositorio vacío en GitHub y ejecuta desde la carpeta que contiene `main.py` (reemplaza la URL por la de tu repositorio):

```bash
git init
git add .
git commit -m "Preparar el agente de scooters para Render"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/agente-scooter.git
git push -u origin main
```

## 2. Datos y persistencia

**La configuración Free sirve para una demo temporal.** Al suspenderse, reiniciarse o desplegarse otra vez el servicio, Render descarta los cambios del almacenamiento local. La aplicación volverá a cargar los cuatro CSV del repositorio. Después de 15 minutos sin actividad, la siguiente visita puede tardar alrededor de un minuto.

Para conservar los nuevos alquileres y pagos desde el primer uso, configura un **servicio de pago con disco persistente** antes de registrar operaciones. En `render.yaml`, cambia `plan: free` por `plan: starter`, añade el bloque `disk` al mismo nivel que `plan` y agrega `DATA_DIR` a la lista `envVars` existente. El siguiente extracto muestra la indentación dentro del servicio:

```yaml
    plan: starter
    disk:
      name: datos-scooters
      mountPath: /var/data
      sizeGB: 1
    envVars:
      # Conserva aquí las variables existentes y agrega esta entrada.
      - key: DATA_DIR
        value: /var/data
```

Sube el cambio y revisa el costo del servicio y del disco en Render antes de aplicar el Blueprint. La app crea `/var/data/scooters.sqlite3` en el primer inicio. En los siguientes reutiliza esa base. Activar el disco después de usar Free inicializa el disco con los CSV originales. El historial de conversación se guarda en memoria por navegador y empieza de nuevo cuando el proceso se reinicia, incluso si usas disco.

## 3. Configuración manual equivalente

Si ya creaste el servicio con el Blueprint, puedes omitir esta sección. Para crearlo manualmente elige **New → Web Service**, conecta el mismo repositorio y usa estos valores:

| Campo | Valor |
|---|---|
| Language | Python 3 |
| Branch | La rama que contiene el proyecto |
| Root Directory | Vacío si `main.py` está en la raíz |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1` |
| Health Check Path | `/healthz` |
| Instance Type | Free para la demo temporal |
| Environment | `PYTHON_VERSION=3.12.14`, `PROVEEDOR=gemini`, `MODELO=gemini-3.5-flash-lite`, `GOOGLE_GENAI_USE_VERTEXAI=FALSE`, además de `GEMINI_API_KEY` y `APP_PASSWORD` |

Pulsa **Deploy Web Service**. Render asigna el puerto. El proceso único conserva el contexto de la conversación entre mensajes.

## 4. Usar OpenAI u Ollama Cloud

Para mantener el proveedor OpenAI seleccionado en el ZIP original, o usar Ollama Cloud, edita el Blueprint **antes del despliegue**. Cambia el Build Command a `pip install -r requirements-alternativos.txt`. Edita los valores de `PROVEEDOR` y `MODELO` y reemplaza la entrada `GEMINI_API_KEY` por la clave de la tabla, conservando `sync: false`. Mantén `APP_PASSWORD`. En la configuración manual usa los mismos valores en **Environment**.

| Proveedor | PROVEEDOR | MODELO | Clave solicitada |
|---|---|---|---|
| OpenAI | `openai` | Un modelo de tu cuenta que admita herramientas, por ejemplo `gpt-4o-mini` si está habilitado | `OPENAI_API_KEY` |
| Ollama Cloud | `ollama` | Un modelo de nube con herramientas habilitado en tu cuenta. El original usa `gemma4:31b` | `OLLAMA_API_KEY` |

Escribe el identificador de modelo sin el prefijo `openai/`. El adaptador agrega ese prefijo. La clave histórica `OPEN_API_KEY` también se reconoce para OpenAI. Si editas un Blueprint que ya existe, añade la nueva clave directamente en **Environment** del servicio, ya que Render solo solicita secretos `sync: false` al crear el Blueprint.

## 5. Ejecutar en tu computadora

Usa Python 3.12, abre una terminal en la carpeta del proyecto y crea un entorno virtual:

```bash
python -m venv .venv
```

Actívalo con `source .venv/bin/activate` en macOS/Linux o `.\.venv\Scripts\Activate.ps1` en PowerShell. Si tu sistema usa `python3`, utiliza ese comando para crear el entorno. Copia `.env.example` a `.env` y completa `GEMINI_API_KEY`. Si defines `APP_PASSWORD`, el usuario local también será `admin`.

```bash
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Abre [http://127.0.0.1:8000](http://127.0.0.1:8000). En local la base se guarda en `var/scooters.sqlite3`.

## Si algo falla

| Síntoma | Qué revisar |
|---|---|
| Render no encuentra el Blueprint o `main` | Verifica en GitHub la rama, la raíz y que hayas subido las carpetas descomprimidas. |
| El despliegue falla | Abre **Events → despliegue → Logs**. Revisa el primer error de instalación o de arranque y compáralo con la configuración de la sección 3. |
| La web pide credenciales otra vez | Usa `admin` y `APP_PASSWORD`. La clave de Gemini va únicamente en la configuración del servidor. |
| La página abre pero el chat falla | Abre `/healthz` en el mismo dominio. `{"status":"ok"}` confirma que responde FastAPI. Revisa en **Environment** el proveedor, el modelo y la clave. Si aparece un error de cuota, revisa el proyecto asociado a esa clave en AI Studio. |
| Hubo un error al registrar un pago o alquiler | Consulta el detalle antes de repetir la operación. El registro puede haberse completado antes de que el proveedor devolviera el texto final. |

Documentación: [Blueprints](https://render.com/docs/infrastructure-as-code) · [Web Services](https://render.com/docs/web-services) · [Plan Free](https://render.com/docs/free) · [Discos persistentes](https://render.com/docs/disks) · [Modelos Gemini](https://ai.google.dev/gemini-api/docs/models).
