# Práctica Interactiva - Programación Desde Cero

Este repositorio contiene una plataforma educativa para practicar fundamentos de programación mediante ejercicios con validación automática basada en tests.

El proyecto está diseñado para cumplir dos objetivos:

- Proveer una **versión offline**, descargable y usable de forma independiente, para practicar ejercicios de programación en un entorno local y sin interfaz gráfica.
- Desarrollar una **versión web** que permita resolver los mismos ejercicios desde el navegador, reutilizando exactamente el mismo contenido y los mismos tests.

El foco del proyecto está puesto en el razonamiento algorítmico, la lectura de errores reales y la práctica cercana a un entorno profesional, evitando abstracciones innecesarias, dependencias externas y ayudas automáticas.

## Reportar bugs

Si encontraste un problema con el funcionamiento de la plataforma, [reportalo acá](https://github.com/patr1c1a/plataforma-practica-interactiva/issues/new?template=bug_report.md).

## Sitio en producción

La aplicación está desplegada en [Render](https://dashboard.render.com/).

El sitio puede accederse desde la url [code.patriciaemiguel.com](https://code.patriciaemiguel.com).

## Filosofía del proyecto

- Servir como continuación práctica del curso introductorio ofrecido en el canal "Programación Desde Cero".
- Priorizar fundamentos y razonamiento por sobre herramientas.
- Proveer en la versión offline un entorno que permita familiarizarse con la terminal.
- Mantener el proyecto simple y mantenible.

---

## Estructura general del repositorio

```raw
plataforma-practica-interactiva/
│
├── content/  # Contenido educativo (versión offline)
│├── python/
││├── ESP/
│└└── ENG/
│
├── web/      # Versión web
│
├── runtime/  # Directorios temporales de ejecución
│
├── requirements.txt  # Dependencias necesarias
│
├── LICENSE.md  # Licencia de uso
│
└── README.md
```

---

## Objetivo de los ejercicios

Esta herramienta permite practicar ejercicios de programación, desde un nivel inicial.

Los ejercicios se enfocan en desarrollar habilidades algorítmicas y de razonamiento lógico, así como aprender a trabajar con las bases de la programación y los tipos de datos fundamentales. No se centra en aprender los detalles de un lenguaje en particular.

Los ejercicios se dividen en temas para ayudar a practicar ciertos tipos y estructuras de datos, pero eso no excluye otras posibles soluciones (que podrían incluso ser más eficientes).

---

## Versión offline (contenido educativo)

La "versión offline" no requiere conexión a internet (se puede ejecutar totalmente "offline"). Basta con tener Python instalado y usar un editor de texto (o un IDE) para resolver los ejercicios y una terminal para ejecutar las pruebas que los verifican.

La versión offline del proyecto se encuentra en:

`content/python/`

Dentro de esta carpeta hay dos versiones equivalentes del mismo contenido:

- `ESP/` → versión en español  
- `ENG/` → versión en inglés  

Cada una de estas carpetas **puede usarse de forma independiente**, sin necesidad de la versión web.

### Cómo está planteado el proyecto offline

Se presenta una serie de funciones incompletas (sin su cuerpo), junto con documentación que indica cómo debería comportarse cada función.

Además, cada función tiene asociadas pruebas unitarias (tests).

El objetivo es completar el cuerpo de las funciones de acuerdo a la consigna, de manera que todas las pruebas pasen.

Al ejecutar los tests:

- si todos pasan, el ejercicio está correctamente resuelto;
- si alguno falla, se muestra el error real producido, junto con el valor esperado.

### Estructura de la versión offline

Dentro de `content/python/ESP` (y de forma análoga en `ENG`) se encuentran:

```raw
ESP/
├── src/   # Archivos con funciones incompletas
├── tests/   # Tests unitarios (no deben modificarse)
├── ejecutar_tests.py   # Runner para ejecutar múltiples categorías
├── LICENSE.md   # Licencia de uso
└── README.md   # Readme para usuarios de la versión offline
```

Los ejercicios están organizados por categorías con dificultad incremental:

1. Números  
2. Strings  
3. Listas y tuplas  
4. Conjuntos y diccionarios  

### Requisitos para usar la versión offline

- Python 3 instalado (no se requieren dependencias externas).
- Editor de texto o IDE.
- Terminal / línea de comandos (que puede estar incoporada en el IDE).

### Resolver un ejercicio en la versión offline

Seleccionar el archivo relacionado al tema sobre el cual se desea trabajar (números, strings, listas y tuplas, conjuntos y diccionarios).

En cada archivo hay funciones que representan cada ejercicio. Estas funciones tienen varias partes:

- La firma: indicando nombre de la función y parámetros.
- Documentación: que explica lo que la función debe hacer y retornar. Incluye ejemplos, lista de parámetros y valor de retorno.
- La instrucción "pass" que solo permite que el código ejecute aunque un ejercicio no haya sido resuelto.

Para resolver un ejercicio, el algoritmo debe escribirse en reemplazo de la palabra clave "pass" (la cual debe eliminarse).

Finalmente, se deben correr las pruebas para verificar la solución. Las pruebas pueden ejecutarse:

- para una sola función (ejercicio),
- para un archivo completo,
- para los 4 archivos.

### Verificar los ejercicios (correr pruebas) en la versión offline

Para ejecutar las pruebas, es necesario ubicarse dentro de la carpeta ESP (o ENG) antes de correr los comandos.

Ejemplo:

```bash
cd content/python/ESP
```

#### Ejecutar una única prueba de un ejercicio

Ejemplo: ejecutar solo la prueba `test_menor` del archivo `tests_numeros.py`:

`python -m unittest -v tests/tests_numeros.py -k test_menor`

#### Ejecutar todas las pruebas de una categoría

Ejemplo: ejecutar todas las pruebas del archivo `tests_numeros.py`:

`python -m unittest -v tests/tests_numeros.py`

#### Ejecutar todos las pruebas del proyecto

Para ejecutar las pruebas de todas las categorías, utilizar el runner provisto:

`python ejecutar_tests.py`

---

## Versión web

La versión web del proyecto se encuentra en la carpeta:

`web/`

Esta versión permite:

- seleccionar tema claro/oscuro (con el oscuro siendo el tema por defecto),
- seleccionar una categoría de ejercicios,
- seleccionar un ejercicio a resolver,
- ejecutar las mismas pruebas que se usan en la versión offline,
- ver detalles sobre la ejecución de las pruebas,
- ver el progreso de ejercicios intentados o completados en cada categoría,
- exportar e importar el progreso de resolución de ejercicios,
- reiniciar un ejercicio o resetear el progreso completo.

La versión web reutiliza exactamente el mismo contenido y las mismas pruebas que la versión offline.

El contenido educativo no se duplica ni se modifica para adaptarse a la web.

---

## Salida de tests en versión web

- La salida "Ver detalles" se sanitiza para no exponer internals de tests (rutas, nombres internos y frames de traceback).
- Se muestra al inicio `Tests ejecutados: X`, donde `X` es la cantidad de subtests ejecutados para ese ejercicio.

---

## Unit tests

Deben correrse desde la carpeta raíz del proyecto y dentro del entorno virtual, donde antes deben instalarse los paquetes necesarios: `pip install -r requirements.txt`.

Correr todos los unit tests: `python -m unittest discover -s web/tests -v`.

Correr solo un archivo de unit tests: `python -m unittest web.tests.archivo -v` (reemplazando "archivo" por el nombre del archivo, por ejemplo: "test_security_regressions").

---

## Sandbox de ejecución web

La versión web ejecuta las pruebas de usuarios en un contenedor Docker aislado por defecto.

### Construcción de imagen (primera vez)

Desde la raíz del proyecto:

`docker build -t plataforma-practica-interactiva-runner:latest -f web/sandbox_runner/Dockerfile .`

Solo se deberá volver a correr este comando si se modifica web/sandbox_runner/Dockerfile.

### Ejecución local del proyecto web

- Activar el entorno virtual
- Instalar dependencias: `pip install -r requirements.txt`
- Levantar la app (ejemplo): `uvicorn web.main:app --reload`
- Docker no es necesario para levantar la app.
- Docker sí es necesario para ejecutar código de usuarios cuando `EXECUTION_SANDBOX_PROVIDER=docker` (default).
- Verificar imagen Docker disponible (opcional, recomendado): `docker images | findstr plataforma-practica-interactiva-runner`
- Si algún proceso queda en ejecución, es necesario matar los procesos Python (ejemplo en Windows: `taskkill /F /IM python.exe`).

### Configuración del sandbox

- `EXECUTION_SANDBOX_PROVIDER`:
  - `docker` (default, recomendado para entorno expuesto a internet)
  - `local` (solo desarrollo local, sin aislamiento OS/container)
- `EXECUTION_ALLOW_LOCAL_IN_PROD`:
  - default: deshabilitado
  - habilita `local` en producción solo si vale `1`, `true` o `yes`
  - recomendado: mantener deshabilitado en internet público
- Restricción opcional para `local`:
  - `EXECUTION_LOCAL_MAX_MEMORY_BYTES`: límite de memoria del proceso hijo en bytes (solo POSIX/Linux)
  - `EXECUTION_LOCAL_MAX_FILE_BYTES`: tamaño máximo de archivos que puede generar el proceso hijo en bytes (solo POSIX/Linux).
  - `EXECUTION_LOCAL_MAX_PROCESSES`: límite de procesos hijo/subprocesos (solo POSIX/Linux).
  - `EXECUTION_LOCAL_MAX_CPU_SECONDS`: límite de CPU del proceso hijo en segundos (solo POSIX/Linux).
  - recomendado si se expone a internet con `local`: definir límites conservadores y ejecutar el servicio con un usuario sin privilegios.
- `EXECUTION_DOCKER_IMAGE`: imagen a usar (default `plataforma-practica-interactiva-runner:latest`)
- Limites opcionales:
  - `EXECUTION_DOCKER_CPUS` (default `0.5`)
  - `EXECUTION_DOCKER_MEMORY` (default `128m`)
  - `EXECUTION_DOCKER_PIDS` (default `64`)
  - El runner Docker se ejecuta con `--cap-drop ALL` y `--security-opt no-new-privileges`

### Límites y protecciones web (entorno público)

- `EXECUTION_ENABLED`:
  - default: `true`
  - si vale `0`, `false` o `no`, deshabilita temporalmente `/run` y responde `503`
  - útil como kill switch operativo sin redeploy de código
- Límite de requests de ejecución por cliente:
  - `RUN_COOLDOWN_SECONDS`:
    - default local/dev: `0`
    - default producción: `3`
    - impone una espera mínima entre ejecuciones aceptadas del mismo cliente/IP
  - `RUN_RATE_LIMIT_WINDOW_SECONDS` (default `60`)
  - `RUN_RATE_LIMIT_MAX_REQUESTS`:
    - default local/dev: `20`
    - default producción: `8`
  - `RUN_RATE_LIMIT_MAX_TRACKED_CLIENTS`:
    - default local/dev: `5000`
    - default producción: `2000`
  - `TRUST_X_FORWARDED_PROTO` (default deshabilitado)
  - `TRUST_X_FORWARDED_FOR` (default deshabilitado)
  - `TRUSTED_PROXY_IPS` (lista de IPs confiables separadas por comas; aplica para `X-Forwarded-For` y `X-Forwarded-Proto`)
  - Recomendado: habilitar `TRUST_X_FORWARDED_FOR` y/o `TRUST_X_FORWARDED_PROTO` solo detrás de un reverse proxy confiable y configurando `TRUSTED_PROXY_IPS` (advertencia: si se activan y `TRUSTED_PROXY_IPS` queda vacío, la app puede confiar en headers enviados por clientes no confiables, inseguro para internet público)
- Límite global de ejecuciones simultáneas:
  - `RUN_MAX_CONCURRENT_EXECUTIONS`:
    - default local/dev: `4`
    - default producción: `1`
- Límite de tamaño de body para `/run`:
  - `RUN_MAX_REQUEST_BODY_BYTES` (default `65536`)
- CSP configurable:
  - `SECURITY_CONTENT_SECURITY_POLICY` (si no se define, se usa una política segura por defecto)

### Configuración recomendada para hosting público sin Docker

Si se expone el proyecto en internet con `EXECUTION_SANDBOX_PROVIDER=local`, usar un host
"descartable", sin secretos, sin bases de datos ni credenciales compartidas con otros sistemas.
Esta configuración reduce riesgo operativo, pero no ofrece el mismo nivel de aislamiento que
`EXECUTION_SANDBOX_PROVIDER=docker`.

Valores recomendados:

- `EXECUTION_SANDBOX_PROVIDER=local`
- `EXECUTION_ALLOW_LOCAL_IN_PROD=true`
- `EXECUTION_ENABLED=true`
- `RUN_MAX_CONCURRENT_EXECUTIONS=1`
- `RUN_COOLDOWN_SECONDS=3`
- `RUN_RATE_LIMIT_WINDOW_SECONDS=60`
- `RUN_RATE_LIMIT_MAX_REQUESTS=8`
- `RUN_RATE_LIMIT_MAX_TRACKED_CLIENTS=2000`
- `RUN_MAX_REQUEST_BODY_BYTES=65536`
- `EXECUTION_TIMEOUT_SECONDS=5`
- `EXECUTION_MAX_OUTPUT_CHARS=12000`
- `PYTHON_ENV=production`

Si el host es Linux/POSIX, además:

- `EXECUTION_LOCAL_MAX_CPU_SECONDS=5`
- `EXECUTION_LOCAL_MAX_PROCESSES=1`
- `EXECUTION_LOCAL_MAX_MEMORY_BYTES=134217728`
- `EXECUTION_LOCAL_MAX_FILE_BYTES=1048576`

Operación recomendada:

- Ejecutar la app con un usuario sin privilegios
- No cargar secretos en variables de entorno
- No compartir el host con otros servicios importantes
- Usar `EXECUTION_ENABLED=false` como kill switch si hay abuso

Correr sin Docker solo en local:

`EXECUTION_SANDBOX_PROVIDER=local uvicorn web.main:app --reload`

En PowerShell (Windows):

`$env:EXECUTION_SANDBOX_PROVIDER="local"; uvicorn web.main:app --reload`

---

## Explicador de errores

Esta función está disponible en la versión web. En la primera versión, permite pedir una explicación solo para errores de tipo `syntax_error`.

La aplicación envía el código y el contexto del error a **Cloudflare Workers AI** mediante su REST API. Se seleccionó el modelo `@cf/meta/llama-3.3-70b-instruct-fp8-fast` debido a que no tiene restricciones de edad del usuario.

La llamada ocurre solo cuando el usuario pulsa el botón para obtener la explicación del error, si el servicio está disponible.

Se utiliza **Pydantic** para validar los datos que recibe el endpoint y la respuesta estructurada del modelo antes de usarla. El modo JSON pide al modelo una respuesta JSON; Pydantic comprueba que tenga los campos, tipos y valores permitidos por la aplicación. Si no cumple ese contrato, se rechaza.

[Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) tiene un límite de "neuronas" (su unidad de medida del uso de inferencia de IA) por día, que se reinicia a las 0 horas UTC. El proyecto tiene previsto un límite diario de estas neuronas.

El contador de uso del explicador de errores es compartido para que persista si Render se reinicia. Ese contador se almacena en un **Durable Object**, controlado por un **Worker**. Los límites establecidos son conservadores, para que no sobrepasen lo permitido en el free tier de Cloudflare.

El mismo Durable Object también guarda los 200 registros de interacción más recientes, para análisis. Este guardado es "best effort": se intenta después de preparar la explicación y no debe retrasarla ni impedir que se entregue. Si falla el guardado o Render se reinicia antes de completarlo, el registro puede perderse.

En el servidor de Render se aplican límites de una solicitud cada 15 segundos, 10 por hora y por cliente/IP, y dos llamadas simultáneas por proceso. Estos límites se reinician si Render reinicia el proceso (el contador diario del Durable Object persiste, de forma independiente).

Si se agota la cuota diaria del proveedor, el explicador de errores queda deshabilitado hasta el siguiente día (considerando la zona horaria UTC).

El Worker y sus pruebas están en `cloudflare/src` y `cloudflare/test`.

La función se controla con `ERROR_EXPLAINER_ENABLED` (por defecto: `false`). También usa `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` y `ERROR_EXPLAINER_CONTEXT_SIGNING_KEY`.

Para preparar el explicador, guarda el [tokenizador fijado de Llama 3.3](https://huggingface.co/unsloth/Llama-3.3-70B-Instruct/resolve/99cd0d2c829e92a67c844f9144c2509632e5c87f/tokenizer.json) en `runtime/tokenizers/llama-3.3.json` en cada entorno que use la función. La aplicación comprueba el archivo antes de usarlo para estimar el tamaño de la solicitud.

### Configuración inicial y prueba local en Windows

1. Iniciar sesión en Cloudflare y verificar que la cuenta esté en **Workers Free**. Con Node.js y npm instalados, abrir PowerShell en la raíz del repositorio y ejecutar:

   ```powershell
   cd cloudflare
   npx.cmd wrangler login
   npx.cmd wrangler deploy
   ```

   Autorizar Wrangler en el navegador, seleccionar la cuenta si se solicita y elegir un subdominio `workers.dev` si todavía no hay uno. Copiar la URL HTTPS que muestra el despliegue. La configuración de `cloudflare/wrangler.jsonc` registra `DailyNeuronBudget` como un Durable Object con SQLite. En la primera solicitud autorizada, el Worker abre la instancia compartida y crea las tablas si aún no existen. Con este despliegue queda configurada la base de datos del explicador, sin pasos adicionales en el panel de Cloudflare. [Guía de despliegue](https://developers.cloudflare.com/workers/get-started/guide/) · [Migraciones de Durable Objects](https://developers.cloudflare.com/durable-objects/reference/durable-objects-migrations/)

2. En la misma ventana de PowerShell, crear el secreto compartido y guardarlo en el Worker. Después, comprobar que el Worker responde:

   ```powershell
   $env:QUOTA_WORKER_SHARED_SECRET = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
   $env:QUOTA_WORKER_SHARED_SECRET | npx.cmd wrangler secret put QUOTA_WORKER_SHARED_SECRET
   $env:QUOTA_WORKER_URL = (Read-Host "URL HTTPS del Worker").TrimEnd("/")
   Invoke-RestMethod -Uri "$env:QUOTA_WORKER_URL/v1/status" -Headers @{
       Authorization = "Bearer $env:QUOTA_WORKER_SHARED_SECRET"
   }
   ```

   Usar la URL base, sin `/v1/status`. El Worker recién creado debe devolver `exhausted: false` y la fecha UTC. Esta consulta no consume presupuesto de IA. Conservar el secreto compartido de forma segura si se va a usar en otra sesión o en Render. [Secretos de Workers](https://developers.cloudflare.com/workers/configuration/secrets/)

3. En el panel de Cloudflare, abrir **Workers AI → Use REST API** en la misma cuenta. Crear un token de Workers AI y copiar el ID de la cuenta. Introducir los valores en PowerShell. El token se usa para llamar al modelo y el secreto compartido del paso anterior se usa para consultar el Worker de cuota. [Configuración de la API de Workers AI](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)

   ```powershell
   $env:CLOUDFLARE_ACCOUNT_ID = Read-Host "ID de la cuenta de Cloudflare"
   $aiToken = Read-Host "Token de Workers AI" -AsSecureString
   $env:CLOUDFLARE_API_TOKEN = [System.Net.NetworkCredential]::new("", $aiToken).Password
   Remove-Variable aiToken
   ```

4. Volver a la raíz del repositorio desde `cloudflare` e iniciar la aplicación. El ejemplo usa el entorno virtual `venv`. Esta configuración habilita el explicador solo para la app iniciada en esta terminal.

   ```powershell
   cd ..
   $env:ERROR_EXPLAINER_CONTEXT_SIGNING_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
   $env:EXECUTION_SANDBOX_PROVIDER = "local"
   $env:ERROR_EXPLAINER_ENABLED = "true"
   .\venv\Scripts\python.exe -m uvicorn web.main:app --host 127.0.0.1 --port 8000
   ```

5. Abrir [el ejercicio `menor`](http://127.0.0.1:8000/exercises/numeros/menor) y ejecutar `def menor(numero1, numero2)` sin los dos puntos finales. Marcar la casilla de consentimiento y pulsar **Explicar este error**. Comprobar que la respuesta esté en español y explique que faltan los dos puntos. Corregir la cabecera, añadir `return min(numero1, numero2)` con la sangría correspondiente y volver a ejecutar. Los tests deben pasar y la explicación anterior debe desaparecer.

### Evaluación antes de activar el explicador en producción

Con la configuración anterior, detener Uvicorn con **Ctrl+C** y ejecutar estos comandos desde la raíz del repositorio. La evaluación usa 30 casos sintéticos y puede reservar hasta 6.960 Neurons. Usar un nombre nuevo para cada informe.

```powershell
New-Item -ItemType Directory -Force runtime/tmp | Out-Null
.\venv\Scripts\python.exe -m web.evals.error_explainer_eval --live --output runtime/tmp/explainer-live.json
```

Completar los campos `review` de cada respuesta. Después, utilizar el siguiente comando para calcular el resultado sin hacer nuevas llamadas al modelo:

```powershell
.\venv\Scripts\python.exe -m web.evals.error_explainer_eval --review runtime/tmp/explainer-live.json --output runtime/tmp/explainer-scored.json
```

Mantener `ERROR_EXPLAINER_ENABLED=false` en producción hasta verificar la configuración y obtener `metrics.release_ready: true` en la evaluación revisada.
