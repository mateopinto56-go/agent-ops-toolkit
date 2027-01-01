[English](README.md) | Español

# agent-ops-toolkit

Cuatro herramientas pequeñas de línea de comandos para quien ejecuta agentes u otros trabajos largos en su propia máquina. Cortan un comando que tarda demasiado, miran la memoria libre antes de empezar un trabajo pesado, cambian el modelo de muchos agentes a la vez y dicen qué falta de una lista de resultados.

No aíslan nada: un comando lanzado con `bounded-run` conserva todos los permisos de tu usuario.

## Pruébalo con una sola orden

```sh
uv run -q --script https://raw.githubusercontent.com/mateopinto56-go/agent-ops-toolkit/v0.3.0/bin/bounded-run --timeout 1 -- sleep 5
```

Corta `sleep 5` al cabo de un segundo y sale con 124. Necesitas [uv](https://docs.astral.sh/uv/); no hay que clonar nada.

![Terminal: bounded-run corta al segundo una orden de cinco segundos, salida 124. mem-gate dice PRESSURE, free=22.9% swap=8114MB, y el trabajo pesado no arranca](docs/demo.gif)

La segunda orden de la grabación es `mem-gate && ./heavy-job`: la máquina tenía 8114 MB en swap, más de los 2048 que admite por defecto, y `heavy-job` no arrancó.

> **Si usas la v0.1.0, puedes perder un archivo:** su `bounded-run --log` vacía el archivo que nombra, aunque lo use el comando, como en `bounded-run --log deploy.sh -- bash deploy.sh`. Desde la v0.2.0 se niega a arrancar si ese archivo es el comando, uno de sus argumentos o su entrada estándar. No ve un archivo nombrado dentro de un texto más largo, como en `sh -c "cat data.txt"`, ni uno que el comando abra por su cuenta: ese se sigue vaciando. En cualquier versión, lo seguro es dar a `--log` el nombre de un archivo nuevo.

| Herramienta | Qué hace |
| --- | --- |
| `bin/bounded-run` | Ejecuta un comando con límite de tiempo (`--timeout`, 600 segundos por defecto; mata el grupo de procesos, exit 124) y una cola de salida acotada; la salida completa queda en un archivo de registro. |
| `bin/mem-gate` | Sale con 0 solo si la memoria libre y el swap permiten trabajo pesado (macOS y Linux). Úsalo como `mem-gate && start-job`. |
| `bin/profile-switch` | Aplica un perfil con nombre (modelo y esfuerzo por agente) a una carpeta de archivos JSON de agentes, con vista previa `--dry`. Si el archivo de alguno de los agentes del perfil no es JSON válido, no escribe nada. |

## Instalación

Con [uv](https://docs.astral.sh/uv/), una sola orden deja `bounded-run`, `mem-gate`, `profile-switch` y `n-of-n` en tu PATH:

```sh
uv tool install git+https://github.com/mateopinto56-go/agent-ops-toolkit
```

Si uv avisa de que su carpeta no está en tu PATH, corre `uv tool update-shell` y abre otra terminal. `uv tool uninstall agent-ops-toolkit` quita las herramientas. O desde una copia del repositorio:

```sh
git clone https://github.com/mateopinto56-go/agent-ops-toolkit.git && cd agent-ops-toolkit && chmod +x bin/*
export PATH="$PWD/bin:$PWD/tools/n-of-n/bin:$PATH"
```

Python 3.8+. Solo biblioteca estándar.

## Lo instalamos por ti

¿Prefieres no montarlo tú? Lo hacemos por ti:

- ponemos `bounded-run` y `mem-gate` delante de tus agentes, trabajos de CI o tareas programadas;
- ajustamos tiempos límite, el tamaño del final del log que se muestra, umbrales de memoria y perfiles de `profile-switch` a tus máquinas;
- lo dejamos probado, documentado y entregado a tu equipo.

Cuéntanos qué usas hoy y te respondemos con alcance y plazo antes de empezar: [Lo instalamos por ti](https://github.com/mateopinto56-go/agent-ops-toolkit/blob/main/docs/lo-instalamos.md?utm_source=github&utm_medium=readme&utm_campaign=agent-ops-toolkit).

## Ejemplo

Para probarlo sin ningún archivo tuyo:

```sh
bounded-run --timeout 2 -- sleep 10
```

Corta el comando a los 2 segundos e imprime `exit=124` con la ruta del registro. Con tus propios comandos:

```sh
bounded-run --timeout 120 --tail 2000 -- npm test
mem-gate --min-free-pct 20 --max-swap-mb 1024 && ./launch-workers.sh
profile-switch apply economy --profiles examples/profiles.example.json --agents-dir ./agents --dry
```

`npm test`, `./launch-workers.sh` y `./agents` representan tu propia orden, tu script y tu carpeta de agentes (ninguno está en este repositorio). `profile-switch` espera un archivo JSON por agente, `<agents-dir>/<agente>.json` (por ejemplo `agents/reviewer.json`), y solo cambia sus claves `model` y `effort`; el nombre de un agente puede llevar espacios o tildes, pero si lleva una barra o empieza por punto se omite; los agentes sin archivo `.json` se omiten, y si la carpeta no existe es un error.

`bounded-run --log test -- npm test` funciona una vez y la siguiente se rechaza, porque `test` ya es un archivo y también un argumento: usa un nombre como `test.log`.

## También en este repositorio

- [`n-of-n`](tools/n-of-n/README.es.md): compara una lista con una carpeta de resultados y dice cuáles faltan o están vacíos.

## Pruebas

```sh
bash tests/run.sh
```

## Licencia

MIT, ver [LICENSE](LICENSE).
