# Prueba de viabilidad en Windows (2026-12-08)

VM Windows 11 Pro sin GPU, Python 3.13 y PySide6 6.12.1. Rama `work/windows-prueba` (no se une a `main`).

## Funciona (visto en la VM)
- El núcleo arranca; Desktop abre con PySide6 y carga ofertas, catálogo e imágenes de la tienda.
- Detecta un juego de Steam instalado (Banana), lo lanza y lo marca «Jugando».

- Carátulas, ofertas, ficha (requisitos de Windows), última sesión y tiempo jugado.
- Big Mode abre y muestra Inicio y Biblioteca sin adaptaciones.

## Falla o falta
- Fase 1 pendiente: ocultar opciones solo de Linux (sin revisar los ajustes en Windows) y pruebas en CI de Windows.
- Se necesitan dos consolas e instalar Python a mano; la ventana no tiene el icono de Omnia.
- Desactivado: mando, modo juego, audio, Discord, energía, actualizador, escritorio en capa.
- Sin probar: navegación completa de Big Mode con teclado y mando, otras tiendas, emuladores, ports, rendimiento.

## Esfuerzo estimado (semanas de trabajo; orientativo)
| Fase | Contenido | Semanas |
|---|---|---|
| 1. Base usable | Carátulas, historial, requisitos de Windows, ocultar opciones de Linux, pruebas en CI de Windows | 1–2 |
| 2. Instalador | Ejecutable sin Python previo, accesos directos, actualizaciones (firma de código aparte, de pago) | 1–2 |
| 3. Big Mode y mando | XInput, botón guía, foco de ventanas, audio y energía | 2–4 |
| 4. Tiendas | Epic, GOG, Amazon, EA y Ubisoft en Windows | 2–3 |
| 5. Emuladores y ports | Catálogo y recetas para binarios de Windows | 2 o más |

## Recomendación
Es viable: la interfaz y la API se reutilizan casi tal cual. Seguir solo por etapas: fase 1 y un prototipo de Big Mode con mando
en un PC real con GPU, antes de invertir en instalador y tiendas. En Windows ya hay bibliotecas asentadas (p. ej. Playnite);
lo que puede distinguir a Omnia es Big Mode, así que eso es lo que conviene validar. Mantener dos plataformas es un coste permanente.
