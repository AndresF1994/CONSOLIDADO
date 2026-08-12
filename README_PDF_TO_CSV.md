# Convertidor PDF a CSV de Consolidados

Proyecto separado para transformar archivos PDF tipo `Consolidado de Valoraciones por Curso` en CSVs individuales, uno por cada consolidado detectado.

## Objetivo

- Tomar una carpeta con uno o varios PDFs.
- Generar exactamente un CSV por cada consolidado detectado.
- No crear archivos combinados.
- Dejar los CSV listos para analizarlos despues con el proyecto `academic_consolidator`.

Si un mismo PDF trae varios cursos, el convertidor separa cada curso y genera un CSV distinto para cada uno.

## Uso

```powershell
python -m pdf_csv_consolidator --input-dir .\PRIMER_PERIODO --output-dir .\reportes_csv --debug
```

O con el wrapper:

```powershell
python .\pdf_to_csv_main.py --input_dir .\PRIMER_PERIODO --output_dir .\reportes_csv --debug
```

## Estrategia

- Intento principal con `pdfplumber.extract_tables()`.
- Fallback por lineas con expresiones regulares.
- Filtrado de leyendas, filas resumen y encabezados repetidos.
- Validacion estricta: si una fila no es confiable, no se exporta.
