# Notas para el informe: bloque tracker (contador de saltos)

> **Solo local, no se sube a git.** Son apuntes para escribir la parte "Sistema propuesto: tracker, ampliaciones y salida de vídeo".
>
> **Espacio:** el informe entero son 5 páginas. Para este bloque, como mucho **~1,5 páginas + 1 figura compuesta**. Priorizar: pipeline (1), decisiones clave (3, solo las marcadas ★), resultados (5) y limitaciones (6). El resto es para tener la justificación a mano si el profesor pregunta.

---

## 1. Qué hace (2-3 frases para el informe)

Contador de saltos a la comba: una cámara fija en el suelo sigue la **zapatilla azul derecha** y cuenta un salto cada vez que el pie sube y baja. Solo arranca después del desbloqueo con H-O-L-A en LSE (bloque de seguridad). Todo es visión clásica, sin deep learning, con técnicas de los Labs 1, 3, 4 y 5.

## 2. Pipeline (y de qué lab sale cada paso)

| Paso | Qué hace | Lab |
|---|---|---|
| 1. Cámara | Frames sin distorsión (calibración) y en espejo, con la `Camera` del bloque de seguridad | Calibración (Lab 2) |
| 2. Segmentación azul | HSV + `inRange` (95-125, S ≥ 30, V ≥ 80); se ignora el 45 % superior de la imagen (el jersey azul) | Lab 1 |
| 3. Limpieza | Apertura (5×5) y cierre (9×9) | Lab 3 |
| 4. Sustracción de fondo | MOG2 (500, 20, True): solo cuenta lo azul **que se mueve** (`bitwise_and`) | Lab 5 B |
| 5. Selección | **Automática** (`--auto`, la que usa `main.py`): tras una cuenta atrás de 5 s, primera caja de píxeles azules en movimiento a la derecha de la mediana (percentiles 5-95), más ancha que alta y menor que 1/8 de la imagen. A mano (`n` / `s` + `selectROI`) sigue disponible para los vídeos | Lab 1 + Lab 5 B (+ numpy); a mano: Lab 5 D |
| 6. Tracker | Histograma de Hue + `calcBackProject` + `meanShift` | Lab 5 D |
| 7. Corrección de pie | Si la ventana queda en el pie izquierdo o vacía, se lleva al pie derecho: mediana de las x y percentil 95 de las y de los píxeles azules en movimiento a la derecha de la mediana | numpy |
| 8. Kalman | Estado [x, y, vx, vy], predice cuando el zapato no se ve | Lab 5 D |
| 9. Señal | Altura de la suela en cada frame | — |
| 10. Conteo | Salto = **máximo local** de la altura que sube y baja más de `H_MIN` | Lab 4 (`isPixelAnExtremum`), Lab 3 (supresión de no máximos) |
| 11. Conteo en directo | Cada frame se revisa con 0,6 s de retraso (`MAX_AIR`): hace falta ver la bajada | — |
| 12. Temporizador | En directo cuenta durante `JUMP_TIME` = 30 s desde que encuentra la zapatilla, se para solo y enseña "FIN - SALTOS: N" | — |
| 13. Salida | Caja, contador, FPS y tiempo con `rectangle` / `putText`; vídeo guardado con `VideoWriter` (mp4v) con `--save` | Lab 5 B.4 |
| 14. Integración | `main.py`: desbloqueo LSE → `run_tracker` → `track_shoe(grabber=…, auto=True)`. Los dos bloques usan la misma cámara (`FrameGrabber`); `VideoSource` le pone el tiempo a cada frame | — |

## 3. Decisiones y por qué (lo que se fue cambiando)

| Se probó | Problema | Solución final |
|---|---|---|
| ★ Zapato **negro** (plan inicial) | El negro solo se distingue por V bajo y se confunde con sombras, pelo o muebles oscuros | Zapatillas **azules**: tienen un tono (Hue) claro y se pueden seguir con el histograma de Hue del Lab 5 |
| Seguir los dos pies | Mucho más complejo (asociar cada pie con su caja) | ★ Solo el **pie derecho**. Saltos con pies juntos o a la pata coja: 1 por salto; alternos: solo los del pie derecho |
| `SMin = 60` | La zapatilla es azul claro (poca saturación): salía con agujeros | `SMin = 30`: el pantalón blanco, la pared y el suelo tienen S ≈ 0 y siguen fuera |
| ★ `meanShift` tal cual (Lab 5) | 1) En saltos rápidos el zapato sale de la ventana y esta se queda "flotando". 2) Los dos zapatos tienen el mismo color: cuando el pantalón tapa el derecho, la ventana salta al izquierdo. 3) Se iba a manchas azules del fondo (cojín, alfombra) | 1) `calcBackProject` solo sobre la máscara azul. 2) **MOG2**: lo del fondo no se mueve. 3) Si la ventana queda a la izquierda de la mediana de los píxeles en movimiento o vacía, se recoloca en el pie derecho |
| Componentes conexas (`connectedComponentsWithStats`) para separar los pies | No se ve en los labs | Mediana de las x de los píxeles en movimiento (`np.nonzero`, `np.median`) |
| ★ Umbral de salto en **píxeles** | Depende de la distancia a la cámara: en `normal_01` el zapato mide ~54 px y en `lento_01` ~33 px | `H_MIN` en **alturas de zapato**: `umbral_px = H_MIN × alto de la caja` |
| `H_MIN` = 1,2 → 0,6 → **0,8** | 1,2 perdía los saltos rápidos y bajos; 0,6 contaba rebotes | 0,8 (ajustado con los vídeos de referencia) |
| ★ Contar al bajar de un umbral fijo, con histéresis | En saltos rápidos el pie no baja del umbral entre dos saltos: contaba 14 de 26 en `normal_01` | Salto = **máximo local** de la altura (mayor que sus vecinos en ±0,25 s) que sube y baja más de `H_MIN`, cada lado en menos de 0,6 s. Es la misma idea que `isPixelAnExtremum` (Lab 4) |
| Suelo fijo | El suelo se mueve dentro del mismo vídeo (la persona se acerca o se aleja) | Con los máximos locales se compara con lo más bajo de antes y de después de cada pico: el suelo da igual |
| ★ Marcar el zapato a mano también en directo | Una sola persona no puede pulsar `s` y estar en su sitio | **Selección automática** con la misma máscara del tracker (azul Y en movimiento, pie derecho a la derecha de la mediana) y una cuenta atrás en pantalla ("Colocate: 5…") para ir a su sitio |
| Selección automática con mín/máx de los píxeles y 1 s de espera | 1) Se cogía la caja al pasar andando cerca de la cámara (caja enorme). 2) Unos pocos píxeles de ruido del fondo (silla azul, cambios de luz de la cámara) estiraban la caja hasta el borde: con `shoe_h` enorme no contaba ningún salto | Percentiles 5-95 en vez de mín/máx, caja más ancha que alta y < 1/8 del ancho de la imagen, y espera de 5 s |
| Exigir que el pie esté quieto varios frames antes de coger la caja | En `normal_01` no llegaba a encontrar la zapatilla y en `lento_01` contaba peor | Descartado |
| ★ Recolocar la ventana con la media de x y el **píxel más bajo** (máx de y) | Con unos pocos píxeles de ruido en el suelo (reflejos, silla transparente), la ventana se quedaba debajo de la zapatilla, en el suelo vacío, y contaba saltos falsos | **Mediana** de x y **percentil 95** de y: el ruido (< 5 % de los píxeles) ya no mueve la ventana. En un vídeo en directo de 27 saltos: 29 → 27 |
| Terminar pulsando `q` | Al ir a la cámara a pulsarla se contaban 2-3 saltos de más | **Temporizador** de 30 s: se para solo |
| Caja automática con la zapatilla entera (máscara azul alrededor) | Contaba peor en las pruebas en directo | Descartado |

## 4. Parámetros finales (`jump_tracker/config.py`)

| Parámetro | Valor | Por qué |
|---|---|---|
| `HSV_LOWER` / `HSV_UPPER` | (95, 30, 80) / (125, 255, 255) | Ajustado con la herramienta de barras del Lab 1 en 4 vídeos y 2 escenarios |
| `SEARCH_TOP` | 0,45 | Por encima está el jersey azul |
| `H_MIN` | 0,8 alturas de zapato | Por encima del temblor (0,1-0,2) y por debajo del salto más bajo |
| `MIN_INTERVAL` | 0,25 s | Nadie salta más de 3-4 veces por segundo: lo más rápido es un rebote |
| `MAX_AIR` | 0,6 s | Un salto de comba está en el aire menos de medio segundo; más tiempo es mover el pie o recolocarse |
| `MIN_PIXELS` | 100 | Menos píxeles azules en movimiento: zapato tapado o quieto |
| MOG2 | 500, 20, True | Los mismos parámetros que en el Lab 5 B.3 |
| `AUTO_WAIT` | 5 s | MOG2 aprende el fondo y da tiempo a ir de la cámara a su sitio |
| `JUMP_TIME` | 30 s | Duración del conteo en directo; así no se cuenta el ir a la cámara para terminar |

## 5. Resultados

Vídeos de referencia grabados con `record_reference.py` (15 s, 30 FPS, 1280×720) y contados a mano (`videos_referencia/conteo_real.md`). El zapato se marca antes del primer salto.

| Vídeo | Tipo | Reales | Contados | Frames sin ver el zapato |
|---|---|---|---|---|
| `lento_01` | pies juntos, lento | 18 | 18 | 18 de 447 |
| `normal_01` | pies juntos, rápido | 26 | 26 | 30 de 434 (al principio, quieta) |
| `pausa_01` | 3 saltos con pausas largas | 3 | 3 | ~125 (la pausa larga, quieta) |

- La primera versión del contador daba 14/26 en `normal_01`. Sirve como ejemplo de por qué se cambió a máximos locales.
- Con la selección automática (1 s de espera): lento 18/18, normal 26/26, pausa 2/3 (en ese vídeo el primer salto llega antes de que termine la espera).

**En directo** (cámara del portátil en el suelo, 1280×720):

| Prueba | Reales | Contados | Nota |
|---|---|---|---|
| Sin comba, saltos seguidos (`main.py` completo) | 27 | 27 | Con la recolocación por percentiles; antes 29 (2 al ir a la cámara) |
| Sin comba, 30 s con temporizador | — | 46 | Cuenta bien todo el rato |
| Con comba, 30 s con temporizador | 26 | 27 | Cuenta una vez por vuelta; los rebotes entre vueltas no superan el umbral. El 1 de más es un paso al colocarse al principio |
| Con comba, empezando ya saltando | ~54 | 34 | La caja se cogió en el aire (118×35): se pierden ~20 saltos al principio. Con una caja bien cogida, el mismo vídeo da 52 |
| Con pausas largas | — | 22 de más | MOG2 absorbe a la persona quieta y la cámara cambia la exposición: falla |

- **FPS:** ~30 FPS en todo el bucle (el de la cámara); el procesado solo es ~11 ms/frame (~90 FPS sin pantalla).

## 6. Limitaciones

- **Selección automática:** coge la zapatilla con el primer movimiento tras la cuenta atrás. Si el usuario ya está saltando o se mueve mucho, la caja puede salir demasiado grande y los primeros saltos no se cuentan. Uso correcto: quieto durante "Colocate" y saltar al ver "Salta!".
- **El umbral depende del tamaño de la caja automática** (`H_MIN × alto de la caja`): con una caja pequeña, los rebotes de la comba cuentan (38 para 22 vueltas en una prueba); con una grande, se pierden saltos bajos.
- **Rebotes con comba:** el contador cuenta cada subida y bajada del pie. Los rebotes entre vueltas (20-30 px) suelen quedar por debajo del umbral, pero no siempre. Separarlos de verdad exigiría detectar la comba.
- **Pausas largas:** quieta, MOG2 mete a la persona en el fondo; además la webcam cambia la exposición sola y MOG2 ve "movimiento" en el fondo (la caja se iba a una silla azul). El sistema está pensado para saltar seguido.
- **Encuadre:** cámara en el suelo con los pies en la mitad inferior de la imagen. Lo de arriba del 45 % se descarta (`SEARCH_TOP`) para que no se cuele la sudadera azul; con la cámara inclinada hacia arriba los pies quedaban en esa zona y no se veían. Se comprueba antes con `--mask`.
- **Sin temporizador**, ir a la cámara a pararlo sumaba 2-3 saltos; con el temporizador ya no.
- **Solo el pie derecho:** en saltos alternos cuenta la mitad (solo los del derecho).
- **Las dos zapatillas tienen el mismo color:** si el pantalón tapa el derecho y se juntan los pies, todavía puede confundirse.
- **Escena:** cámara fija en el suelo, sin objetos azules que se muevan cerca de los pies. Agacharse delante de la cámara (final de `prueba_06`) da saltos falsos.
- **En directo, cada salto se confirma ~0,6 s después de su cima**, porque hay que ver la bajada.

## 7. Futuros desarrollos

- **Seguir los dos pies**, cada uno con su ventana, y contar los dos aterrizajes; si los dos aterrizan con menos de 0,2 s de diferencia, es un solo salto. Con pies juntos aterrizan con menos de 0,1 s de diferencia; alternando, entre 0,3 y 0,5 s.
- **Otros colores de zapatilla**: elegir el rango HSV al empezar, con la herramienta del Lab 1.
- **Detectar la comba** para contar solo vueltas y no rebotes.
- **Umbral independiente de la caja inicial**, por ejemplo midiendo la altura de la zapatilla durante los primeros segundos.
- **Fijar la exposición de la cámara** para que las pausas no confundan a MOG2.

## 8. Figuras disponibles (`pasos/tracker/figuras/`)

- `segmentacion_lento_01_257.png`: original → HSV → `inRange` → sin franja superior → apertura y cierre. **Base de la figura compuesta.**
- `saltos_lento_01.png`, `saltos_normal_01.png`, `saltos_pausa_01.png`: altura del zapato y saltos contados.
- `altura_pie_derecho_pruebas.png`: primeras pruebas en clase (zapato negro → azul).
- `saltos_directo_normal.png`, `saltos_directo_lento.png`, `saltos_directo_parar.png`: pruebas en directo (la de parar sirve para la limitación de las pausas).
- Vídeos de salida en `results/output_videos/`: de ahí se puede sacar un frame con la caja, SALTOS, FPS y TIEMPO para el informe.
- **Pendiente:** frame del vídeo final para el informe y, si cabe, la máscara de MOG2 en la secuencia de transformación.

## 8b. Demo

- Grabación de pantalla (Windows: `Win + Shift + R`), empezada **antes** de lanzar `python main.py --save`.
- HOLA en LSE → "Colocate" (quieta en su sitio) → "Salta!" → 30 s → "FIN - SALTOS: N" → tecla.

## 9. Uso de IA (lo pide el guion)

Indicar qué asistente se usó y para qué. Por ejemplo: planificar los pasos y revisar errores. Las decisiones, las pruebas con la cámara, el código, basado en los labs, y el conteo real de saltos los hizo la autora.
