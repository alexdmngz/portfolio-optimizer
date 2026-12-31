# El proyecto, explicado desde cero

## La idea en un minuto

Tienes dinero y varias empresas donde ponerlo. ¿Cuánto pones en cada una? El programa busca el reparto
con **menos riesgo**, y después comprueba con 61 años de datos reales si eso funciona.

Son tres archivos:

| Archivo | Qué hace |
| --- | --- |
| `portfolio.py` | Calcula el reparto |
| `check.py` | Comprueba si ese reparto baja el riesgo de verdad |
| `charts.py` | Dibuja las gráficas con los resultados de `check.py` |

`test_portfolio.py` contiene las pruebas y `results/`, los resultados.

## Cómo calcula el reparto

1. Descarga los precios de los dos últimos años.
2. Calcula cuánto se movió cada empresa cada día.
3. Busca el reparto cuyo valor se habría movido menos.

A cuánto sube y baja el valor se le llama **volatilidad**, y aquí es la medida del riesgo. La parte de cada
empresa es su **peso**.

**¿Por qué baja el riesgo al repartir?** Porque las empresas no se mueven siempre a la vez. Cuando una baja y otra
sube, los movimientos se compensan en parte.

*Ejemplo.* Una empresa se mueve el doble que otra, y no tienen relación. El reparto con menos riesgo es 80% en la
tranquila y 20% en la otra. No es 100% en la tranquila, porque un poco de la otra compensa.

*Con datos reales.* La gráfica prueba todos los repartos entre energía y salud. La curva es el riesgo de cada uno y
el punto azul es el que elige la fórmula: el más bajo.

![Riesgo de cada reparto entre energía y salud](results/every_split.png)

## Cómo comprueba que funciona

Imagina que estás en 1965. Miras los dos años anteriores, calculas el reparto y lo mantienes un mes. Al mes siguiente
repites, y así hasta 2026. En cada decisión solo se usa lo que ya había pasado: **no se mira el futuro**. También se
descuenta un 0,10% de lo que se compra o se vende.

El resultado se compara con lo más simple, que es repartir a partes iguales:

| | Fórmula | Partes iguales |
| --- | --- | --- |
| Riesgo (volatilidad al año) | 12,1% | 15,5% |
| Peor caída | −43% | −53% |
| Crecimiento al año | 9,9% | 11,3% |
| Ganancia por unidad de riesgo | 0,48 | 0,49 |

**Conclusión:** baja el riesgo un 22%, pero gana menos. Tuvo menos riesgo en 665 de 735 meses y en los 60 años
completos, de 1966 a 2025. Aquí un mes es un bloque de 21 días de mercado, no un mes del calendario.

![Riesgo de la fórmula y de partes iguales](results/risk.png)

## Lo que no hace bien

- **Gana menos.** Un dólar de 1965 se convierte en 329 con la fórmula y en 718 a partes iguales, sin descontar la
  inflación.
- **La ventaja se ha reducido.** Entre 1965 y 1979 había un 29% menos de riesgo. Desde 2013, un 13%.
- **En una caída general apenas ayuda.** A principios de 2020 casi todo bajó a la vez, y había poco que compensar:
  del 15 de febrero al 30 de abril hubo solo un 1% menos de riesgo, y en lo peor, del 19 de febrero al 23 de marzo, un
  2,5% más.
- **Mezclar bolsas con horarios distintos engaña un poco.** La misma noticia llega a sus precios en días distintos, así
  que parecen menos relacionadas de lo que están. El riesgo real de esa mezcla es mayor que el que muestra el programa.
- **Puede poner mucho dinero en un solo sitio**, si es lo más tranquilo.
- **La comprobación usa 10 sectores de EE. UU.**, no empresas sueltas.

## Preguntas que te pueden hacer

**Si gana menos, ¿para qué sirve?** Para quien prefiere menos sustos. Por cada unidad de riesgo gana prácticamente lo
mismo que repartir a partes iguales.

**¿Por qué no busca lo que más va a subir?** Porque lo que ganó una empresa en el pasado dice muy poco de lo que
ganará. El riesgo sí se parece más de un año a otro.

**¿Cómo sabes que es el mejor reparto?** Hay una condición matemática que solo cumple el mínimo: pasar un poco de
dinero de un sitio a otro ya no baja el riesgo. Las pruebas la comprueban en 20 mercados inventados.

**¿Y si faltan precios de una empresa?** Si dejó de cotizar, tiene menos de dos años de precios, le faltan muchos o
alguno es cero o negativo, el programa dice cuál es y no da ningún reparto. Con esos datos el resultado engañaría.

**¿Y si un precio se queda parado?** Parecería una empresa sin riesgo. El programa avisa si el precio no cambia en más de
42 días de mercado seguidos (dos meses en la bolsa, seis semanas en criptomonedas, que cotizan a diario) o si se repite
más de 3 de cada 4 días. Una parada más corta no la detecta, y esa empresa parece más tranquila de lo que es.

**¿Cómo sabes que no haces trampas con el futuro?** Una prueba cambia los datos futuros y comprueba que las decisiones
anteriores no cambian.

**¿Por qué dos años?** Con menos datos el cálculo es poco fiable, y con más se usa información vieja. Es una elección
razonable, pero no está demostrado que sea la mejor.

**¿Usa inteligencia artificial?** No. Es una fórmula de optimización: con los mismos datos da siempre el mismo
resultado.

**¿Lo has programado tú?** Di la verdad: decidiste qué construir y lo programó una IA, Claude. Lo que debes saber es
explicar cada parte.
