[English](README.md) | Español

# agent-ops-toolkit

Tres utilidades pequeñas y sin dependencias para ejecutar procesos automáticos con seguridad.

| Herramienta | Qué hace |
| --- | --- |
| `bin/bounded-run` | Ejecuta un comando con límite de tiempo (mata el grupo de procesos, exit 124) y una cola de salida acotada; la salida completa queda en un archivo de registro. |
| `bin/mem-gate` | Sale con 0 solo si la memoria libre y el swap permiten trabajo pesado (macOS y Linux). Úsalo como `mem-gate && start-job`. |
| `bin/profile-switch` | Aplica un perfil con nombre (modelo y esfuerzo por agente) a una carpeta de archivos JSON de agentes, con vista previa `--dry`. |

## Instalación

```sh
git clone <este repositorio> && cd agent-ops-toolkit && chmod +x bin/*
export PATH="$PWD/bin:$PATH"
```

Python 3.8+. Solo biblioteca estándar.

## Ejemplo

```sh
bounded-run --timeout 120 --tail 2000 -- npm test
mem-gate --min-free-pct 20 --max-swap-mb 1024 && ./launch-workers.sh
profile-switch apply economy --profiles examples/profiles.example.json --agents-dir ./agents --dry
```

## Pruebas

```sh
bash tests/run.sh
```

## Licencia

MIT, ver [LICENSE](LICENSE).

---

¿Lo quieres montado en tu equipo o negocio? → [Lo instalamos por ti](https://github.com/mateopinto56-go/agent-ops-toolkit/blob/main/docs/lo-instalamos.md?utm_source=github&utm_medium=readme&utm_campaign=agent-ops-toolkit)
