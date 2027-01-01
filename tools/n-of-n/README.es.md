[English](README.md) | Español

# n-of-n

Tenías 304 archivos por procesar. ¿Cuántos tienen resultado de verdad? `n-of-n` compara una lista con una carpeta de resultados, nombra los que faltan o están vacíos y sale con 1 hasta que sean 304 de 304.

Un solo archivo, biblioteca estándar de Python 3, sin dependencias.

## Míralo

![Terminal: dos de tres archivos tienen resultado y n-of-n nombra el que falta, sale 1; se añade el resultado y dice 3 of 3, sale 0](docs/demo.gif)

## Uso

```sh
git clone https://github.com/mateopinto56-go/agent-ops-toolkit.git && cd agent-ops-toolkit/tools
n-of-n/bin/n-of-n lista.txt resultados/
```

Si [instalaste las herramientas con uv](../../README.es.md#instalación), no hay que clonar nada: la orden es `n-of-n lista.txt resultados/`.

`lista.txt` tiene un elemento por línea: un archivo, una ruta o cualquier nombre. También vale un `.json` con una lista de textos.

Un elemento está hecho cuando la carpeta, o una carpeta dentro de ella, tiene un archivo con el mismo nombre y con contenido. La extensión no importa: `videos/uno.mp4` está hecho si existe `resultados/uno.json`.

| Opción | Qué hace |
|---|---|
| `--ext .json` | cuenta solo los resultados con esa extensión |
| `--suffix=-resumen` | los resultados se llaman `uno-resumen.json` en vez de `uno.json` |

Códigos de salida: `0` está todo, `1` falta algo o está vacío, `2` no se pudo comprobar (sin lista, lista vacía o sin carpeta).

## Límites

- Comprueba que el archivo existe y no está vacío. No comprueba que el resultado sea correcto ni que esté terminado.
- Compara nombres, no carpetas. Dos elementos como `a/uno.mp4` y `b/uno.mp4` compartirían un mismo resultado; en ese caso se detiene con `2` en vez de contarlo dos veces.
- La extensión es lo que va detrás del último punto: un elemento llamado `v1.2` se busca como `v1`.
- Cuenta cualquier archivo con ese nombre, también el original o un `uno.log`. Usa `--ext` para pedir un tipo.
- Los archivos de la carpeta que no están en la lista no se tienen en cuenta.

## Pruebas

```sh
bash n-of-n/tests/run.sh
```

MIT, ver [LICENSE](../../LICENSE).
