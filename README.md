# Analizador de Consolidados Academicos

Proyecto en Python para analizar consolidados academicos estructurados en CSV o Excel y generar reportes auditables en Excel, sin redondear promedios ni notas. La base ahora esta organizada para reutilizar la misma logica desde CLI, API web y futuras integraciones.

## Estructura actual

```text
CONSOLIDADO/
|-- academic_consolidator/
|   |-- application/
|   |-- domain/
|   |-- infrastructure/
|   |-- interfaces/
|   |-- shared/
|   |-- __main__.py
|   `-- ...
|-- pdf_csv_consolidator/
|-- data/
|   |-- input/
|   `-- output/
|-- datos/
|-- reportes/
|-- docs/
|   `-- ARCHITECTURE.md
|-- tests/
|-- pyproject.toml
|-- requirements.txt
|-- requirements-pdf.txt
`-- requirements-web.txt
```

## Capas

- `domain`: umbrales, entidades y reglas de clasificacion.
- `application`: casos de uso y orquestacion del pipeline.
- `infrastructure`: lectura CSV/Excel, exportacion a Excel y configuracion.
- `interfaces`: CLI actual y base de API web con FastAPI.
- `shared`: utilidades transversales.

## Requisitos

- Python 3.11 o superior
- `pandas`
- `openpyxl`

## Instalacion

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Para la API web:

```powershell
pip install -r requirements-web.txt
```

Para el flujo PDF -> CSV:

```powershell
pip install -r requirements-pdf.txt
```

## Uso por CLI

Compatibilidad conservada:

```powershell
python -m academic_consolidator --input-dir .\datos --output .\reportes\reporte_academico.xlsx
```

Tambien puedes ejecutar solo el analisis sin exportar:

```powershell
python -m academic_consolidator --input-dir .\datos --no-export
```

## Uso por API y web

Levantar servidor local:

```powershell
python -m academic_consolidator.interfaces.web.app
```

Tambien puedes usar la forma corta:

```powershell
python -m academic_consolidator.interfaces.web
```

Abre luego esta URL en el navegador:

- `http://127.0.0.1:8000/`

La interfaz web permite:

- Subir archivos CSV, XLSX, XLS o PDF para una corrida puntual.
- Analizar una carpeta existente del equipo.
- Ver resumen, incidencias y descargar el Excel final.

## Ejecutarlo desde VS Code

1. Abre la carpeta [C:\Users\Personal\Desktop\CONSOLIDADO](C:/Users/Personal/Desktop/CONSOLIDADO) en VS Code.
2. Selecciona el interprete de `.venv` con `Python: Select Interpreter`.
3. Si no has creado el entorno todavia, ejecuta:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-web.txt
```

4. Puedes iniciar la web desde la terminal integrada con cualquiera de estos comandos:

```powershell
python -m academic_consolidator.interfaces.web
```

```powershell
python -m academic_consolidator.interfaces.web.app
```

5. Si prefieres usar `F5`, ya quedo lista la configuracion [launch.json](C:/Users/Personal/Desktop/CONSOLIDADO/.vscode/launch.json). Solo abre la vista `Run and Debug`, elige `Academic Consolidator Web` y ejecuta.

Endpoints base:

- `GET /health`
- `GET /api/v1/config/thresholds`
- `POST /api/v1/analysis/run`
- `POST /api/v1/analysis/from-path`
- `POST /api/v1/analysis/upload`
- `GET /api/v1/analysis/runs/{run_id}/report`

Ejemplo de payload:

```json
{
  "input_dir": "C:\\Users\\Personal\\Desktop\\CONSOLIDADO\\datos",
  "output_path": "C:\\Users\\Personal\\Desktop\\CONSOLIDADO\\reportes\\reporte_api.xlsx",
  "export_report": true
}
```

## Hojas del reporte

- `resumen_general`
- `superior`
- `alto`
- `basico`
- `bajo`
- `alertas_por_asignatura`

## Reglas implementadas

- Superior: `promedio >= 4.7`
- Alto: `4.0 <= promedio < 4.7`
- Basico: `3.3 <= promedio < 4.0`
- Bajo: `1.0 <= promedio < 3.3`
- Alerta baja por asignatura: `nota < 3.3`
- Alerta critica por asignatura: `nota < 2.5`

No se aplican redondeos. Se conservan los decimales exactos del archivo origen.

## Validaciones y ambiguedades

- Si falta una columna administrativa exacta como `DEF` o `ESTUDIANTE`, el archivo queda observado con error auditable.
- Si hay ambiguedad en columnas administrativas, el sistema la reporta en lugar de inventar equivalencias.
- Las columnas administrativas se excluyen de la deteccion de asignaturas.
- Los valores no numericos se convierten en vacio y quedan registrados como incidencia.
- Los PDFs se reconocen como una fuente futura, pero no se simula extraccion inexistente en este pipeline.

## Proximos pasos recomendados

- Agregar autenticacion y control de usuarios para la app web.
- Incorporar cola de tareas para lotes grandes.
- Guardar historial de ejecuciones y archivos procesados.
- Desarrollar un frontend desacoplado que consuma la API.

La documentacion del convertidor PDF a CSV sigue en `README_PDF_TO_CSV.md`.
