# Conteo real de saltos (ground truth)

Saltos del **pie derecho** contados a mano viendo cada vídeo (paso 2). Es la referencia para medir los aciertos del contador (paso 14).

Los vídeos (`.mp4`) y sus `_timestamps.csv` no están en git: están en la carpeta compartida del equipo.

| Vídeo | Tipo de salto | Saltos reales | Notas |
|---|---|---|---|
| prueba_06 | pies juntos | _ | empieza y acaba agachada junto a la cámara |
| prueba_07 | juntos + alterno | _ | empieza y acaba agachada junto a la cámara |
| prueba_08 | pies juntos | _ | empieza y acaba agachada junto a la cámara |
| prueba_09 | pies juntos | _ | al final se acerca a la cámara |
| normal_01 | pies juntos | 26 | en casa, cámara más cerca (zapato ~54 px) |
| lento_01 | pies juntos, lento | 18 | en casa (zapato ~33 px) |
| pausa_01 | pies juntos con una pausa | 3 | en casa; entre 12 y 13 s mueve el pie, no es salto |

`prueba_01` a `prueba_05` están en `descartados/` (pruebas de cámara, sin saltos).
