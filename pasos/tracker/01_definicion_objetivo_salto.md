# Paso 1 — Definición del objetivo: qué cuenta como "salto"

## Rama
`feature/rope-jump-counter`

## Descripción
Antes de escribir código, fijar con precisión qué va a contar el sistema. El guion pide un "Sistema Propuesto" de aplicación libre con un tracker que siga una zona de interés con una bounding box — aquí la zona de interés es un zapato (negro) y la aplicación es un contador de saltos (de comba o a la pata coja, a decidir).

Hay que decidir y documentar:
- **Qué zapato**: uno concreto (el pie dominante) o cualquiera de los dos que esté más centrado/visible. Empezar por uno solo simplifica mucho el Paso 4-5.
- **Qué trayectoria define un salto válido**: subida del centroide del zapato por encima de un umbral de altura (en píxeles o en mm si se usa la escala de la calibración) seguida de una bajada de vuelta cerca del suelo. No vale contar cualquier vibración de la imagen como salto.
- **Encuadre esperado**: cámara fija, usuario de cuerpo entero o solo de cintura para abajo, distancia aproximada a la cámara (afecta al tamaño en píxeles del zapato y por tanto a los umbrales de área del Paso 4).
- **Qué zapato NO cuenta**: calcetines, zapatillas de otro color, el pie descalzo — el sistema solo debe reaccionar a la silueta negra del zapato acordado.

## Cómo hacerlo
1. Grabar 2-3 vídeos cortos de prueba (cámara fija, tú saltando) para tener material real con el que decidir estos puntos, no solo teoría.
2. Medir aproximadamente cuántos píxeles sube el zapato en un salto normal, a la distancia de cámara que vais a usar — ese número orienta el umbral del Paso 9.
3. Escribir aquí mismo las decisiones tomadas (zapato, encuadre, criterio de salto válido) para que el resto de pasos no tengan que volver a discutirlo.

## Qué necesita estar hecho antes
Nada técnico; es el punto de partida, igual que el Paso 1 del bloque de seguridad (`pasos/lse/01_definicion_alfabeto_lse.md` en `feature/sign-language-auth`). Conviene tener ya aprobado por el profesor el planteamiento general del proyecto (seguridad por LSE + contador de saltos), como pide el guion.

## Entregable del paso
Este fichero ampliado con las decisiones concretas (zapato, encuadre, criterio de salto) + los 2-3 vídeos de prueba guardados en `pasos/tracker/videos_referencia/`.

## Decisiones tomadas

- **Zapato**: zapatillas **azul claro** (no negras, como se pensaba al principio). El azul tiene un tono (Hue) claro, así que se puede seguir igual que en el Lab 5 (histograma de Hue + `meanShift`). Rango HSV inicial: `(95, 60, 80)` – `(125, 255, 255)`.
- **Qué se sigue**: **solo el zapato derecho**, con una única caja (un `meanShift` + un `KalmanFilter`, como en el Lab 5). Seguir los dos pies queda como futuro desarrollo.
- **Encuadre**: cámara fija en el suelo, a unos 2-3 m, viendo de frente las piernas. El jersey azul marino también sale en la máscara azul, así que se ignora la parte de arriba de la imagen (por encima del 45 % de la altura).
- **Salto válido**: el zapato derecho sube más de `H_MIN` **alturas de zapato** sobre el suelo y vuelve a bajar. Se cuenta al volver a bajar.
  - Con pies juntos o a la pata coja (pie derecho) cuenta 1 por salto.
  - Saltando alterno cuenta las veces que se levanta el pie derecho.
  - **Tiempo mínimo entre saltos: `MIN_INTERVAL = 0.25` s.** Si el pie vuelve a subir y bajar antes de 0,25 s desde el último salto contado, no cuenta (es un rebote o temblor al aterrizar). Una persona no salta más de 3-4 veces por segundo.
  - **Tiempo máximo en el aire: `MAX_AIR = 0.6` s.** Un salto de comba está en el aire menos de medio segundo. Si el pie se queda "arriba" más tiempo, es que se ha movido el pie o la persona se ha recolocado, y no se cuenta.
- **No cuenta**: estar quieta, andar delante de la cámara, agacharse junto a la cámara (inicio y final de los vídeos de prueba).

## Medidas (vídeos `prueba_06` a `prueba_09`)

Medido automáticamente con la máscara azul (borde inferior del zapato derecho en cada frame):

- Altura del zapato en la imagen: **26-38 px** (la cámara está lejos, el zapato es pequeño).
- Saltos más pequeños (alterno, `prueba_07`): **~45-55 px** de subida. Saltos normales: **80-250 px**.
- Temblor de la detección con el pie quieto: **~10-15 px**.
- El nivel del suelo **cambia** dentro de un mismo vídeo (entre 20 y 80 px) porque la persona se acerca o se aleja de la cámara. Por eso el suelo no puede ser un valor fijo: se tomará como el punto más bajo del zapato en el último segundo.

Con estos vídeos salía un umbral de 35 px, es decir, 1,2 alturas de zapato. Los vídeos nuevos (abajo) muestran que era demasiado alto.

## Medidas (vídeos nuevos `normal_01`, `lento_01`, `pausa_01`)

Grabados en otro sitio (casa), con la cámara en el suelo. Misma medida automática, en **alturas de zapato** sobre el suelo:

| Vídeo | Zapato en la imagen | Subida en cada salto | Notas |
|---|---|---|---|
| `normal_01` | ~54 px (cámara más cerca) | 0,7-1,0 | saltos rápidos y bajos, ~2 por segundo |
| `lento_01` | ~33 px | 1,0-2,8 | |
| `pausa_01` | ~31 px | ~3 | entre 12 y 13 s el pie "sube" ~1 altura y se queda 1 s: no es un salto |

- Temblor con el pie quieto: **0,1-0,2** alturas de zapato.
- `normal_01` está grabado más cerca que los otros dos (zapato casi el doble de grande). Por eso el umbral se da en alturas de zapato y no en píxeles: así vale para las dos distancias.

**`H_MIN = 0.6` alturas de zapato** (en `jump_tracker/config.py`): por encima del temblor y por debajo de los saltos más bajos de `normal_01`. En cada frame, `h_min_px = H_MIN * alto de la caja del zapato`. Es provisional: se ajusta en la fase 4 comparando con `conteo_real.md`.

**`MAX_AIR = 0.6` s** evita contar como salto el caso de `pausa_01` (pie levantado más de un segundo).
