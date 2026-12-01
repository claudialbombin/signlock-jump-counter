# Notas para el informe (bloque tracker)

Ideas y justificaciones que van saliendo durante el desarrollo, para usarlas en el paso 15.

## Futuros desarrollos

### Seguir los dos pies
Ahora solo se sigue el zapato derecho. Para contar bien los saltos alternos (un pie y luego el otro) habría que seguir los dos zapatos, cada uno con su caja (`meanShift` + `KalmanFilter`), y contar cada aterrizaje de cualquiera de los dos pies.

Problema: con los pies juntos, los dos pies aterrizan casi a la vez y se contaría el mismo salto dos veces. Regla propuesta: **si los dos pies aterrizan con menos de 0,2 s de diferencia, es un solo salto**.

Por qué 0,2 s:
- Pies juntos: los dos aterrizan con 1-3 frames de diferencia (a 30 FPS, menos de 0,1 s).
- Alternando pies: con la comba se hacen 2-3 saltos por segundo, así que entre un pie y el otro pasan 0,3-0,5 s.
- 0,2 s queda en medio, con margen a los dos lados.

Riesgo: los dos zapatos son del mismo color, y si los pies se juntan las dos ventanas de `meanShift` pueden acabar sobre el mismo zapato.
