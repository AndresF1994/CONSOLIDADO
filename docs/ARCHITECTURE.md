# Arquitectura Propuesta

## Objetivo

Organizar el proyecto para que la logica academica sea reutilizable desde CLI, API web y futuros procesos asincronos, sin duplicar reglas ni mezclar HTTP con pandas.

## Capas

- `academic_consolidator/domain`: reglas de negocio, umbrales, entidades y agregaciones.
- `academic_consolidator/application`: casos de uso y orquestacion del pipeline.
- `academic_consolidator/infrastructure`: lectura de archivos, exportacion Excel y configuracion.
- `academic_consolidator/interfaces`: puntos de entrada como CLI y API web.
- `academic_consolidator/shared`: utilidades transversales sin logica pedagogica.

## Flujo

1. La interfaz recibe una solicitud.
2. La capa `application` crea un `AnalysisRequest`.
3. La infraestructura carga y normaliza consolidados.
4. El dominio clasifica estudiantes y genera alertas.
5. La infraestructura exporta resultados si la solicitud lo requiere.
6. La interfaz devuelve archivo, mensaje o respuesta HTTP.

## Extension recomendada para la app web

- Agregar autenticacion y autorizacion en `interfaces/web`.
- Crear jobs asincronos para lotes grandes sin tocar la logica de dominio.
- Persistir historial de ejecuciones en una capa `repositories/` separada.
- Incorporar frontend desacoplado consumiendo `/api/v1/...`.
- Integrar soporte real de PDF como adaptador nuevo, no como excepcion dentro del dominio.
