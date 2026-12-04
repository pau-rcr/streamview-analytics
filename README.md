# StreamView Analytics · Solución de visualización (Examen Final Transversal)

Proyecto del curso Visualización de Datos (ADY1104, Duoc UC). Integrantes: Vicente Cancino y Paula Caro.

Solución para que la **Gerencia de Contenidos** de StreamView decida dónde invertir con datos comparables, reglas visibles y un riesgo medido.

**Recomendación:** invertir en películas de terror de presupuesto medio (USD 10–50M) y probar cada caso en el simulador antes de firmar. En ese tramo pierde dinero el 17% del terror contra el 43% del resto (n \= 106 y 1.415).

## Contenido de la carpeta

```
data/
  raw/                  CSV originales (películas y series)
  ref/                  tablas de referencia (nombres de idiomas, coordenadas de países)
  processed/            salidas de src/pipeline.py (no editar a mano)
src/
  pipeline.py           limpieza + cifras clave + datos del dashboard (fuente única de cifras)
  presentacion.js       genera la presentación .pptx
  infografia.html       fuente de la infografía (se exporta a PNG/PDF)
  informe.html          fuente del informe (se exporta a PDF)
notebooks/
  EDA_StreamView_EFT.ipynb   análisis exploratorio y evidencia de la recomendación
dashboard/
  StreamView_Analytics_EFT.html   dashboard interactivo (abrir con doble clic, no requiere internet)
images/                 figuras del EDA, capturas del dashboard e infografía
presentacion/           presentación de la defensa (.pptx y .pdf)
docs/                   informe integrador (.pdf)
requirements.txt
```

## Cómo abrir el dashboard

Doble clic en `dashboard/StreamView_Analytics_EFT.html`. Funciona en Chrome, Edge, Firefox o Safari, sin instalar nada y sin conexión a internet.

El dashboard también es accesible desde cualquier parte con el siguiente link: 
https://pau-rcr.github.io/streamview-analytics/

Vistas: Resumen · Audiencia · Rentabilidad y riesgo · Matriz de decisión · Simulador · Recomendación. Los filtros de tipo, género, país y años recalculan todos los gráficos y la recomendación.

## Cómo reproducir todo

```sh
pip install -r requirements.txt
python src/pipeline.py                          # regenera data/processed/*
jupyter nbconvert --to notebook --execute --inplace notebooks/EDA_StreamView_EFT.ipynb
```

`src/pipeline.py` genera `data/processed/streamview_data.json`, que son los datos que lleva el dashboard. Si cambian los CSV, se reemplaza ese bloque de datos dentro del HTML (variable `STREAMVIEW_DATA`).

La presentación se regenera con Node.js (`npm install pptxgenjs react react-dom react-icons sharp`, luego `node src/presentacion.js`).

## Reglas de datos (las mismas en todos los productos)

1. Un título cuenta una sola vez: género y país principal \= primero de la lista.  
2. Faltantes de texto → «No especificado» (excluido de los rankings).  
3. 9 series duplicadas por `show_id` se eliminan → 31.991 títulos.  
4. Calificación solo con **10 o más votos** (20.331 títulos). Un 0 con 0 votos es «sin votos».  
5. Popularidad, nota y ROI se resumen con **mediana** y se muestra el **n**.  
6. Finanzas solo para películas con presupuesto ≥ USD 10.000 e ingresos \> 0 (3.525). ROI \= ingresos ÷ presupuesto.  
7. Rankings financieros: grupos con 20 o más películas.

## Cifras clave

| Indicador | Valor |
| :---- | :---- |
| ROI de la película típica (mediana) | 1,70x (promedio 4,19x) |
| Películas que pierden dinero | 37% (1.294 de 3.525) |
| Terror USD 10–50M , pierde | 17% (n \= 106\) vs. 43% del resto |
| Terror USD 10–50M , ROI típico | 3,41x vs. 1,34x del resto |
| Llegan a 2,5x o más (umbral exigente) | 63% vs. 30% |
| India · pierde | 16% (n \= 197\) |

Limitaciones

ROI bruto (no descuenta marketing ni la parte de los cines), sesgo de selección (solo películas con cifras publicadas), sin datos de usuarios de StreamView (no se mide retención) y resultados históricos, no predicciones.
