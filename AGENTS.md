# Reglas del Proyecto

## Objetivo

Automatizar el analisis de consolidados academicos de estudiantes y generar reportes consistentes usando criterios exactos de clasificacion y alerta.

## Reglas funcionales obligatorias

1. No cambiar umbrales ni asumir reglas pedagogicas adicionales.
2. No usar redondeos para clasificar.
3. Conservar decimales exactos del origen.
4. Reportar ambiguedades de columnas en lugar de inventar equivalencias.
5. Excluir columnas administrativas de la deteccion de asignaturas.
6. Mantener compatibilidad prioritaria con CSV y Excel.
7. Dejar la base de extension preparada para PDF, sin simular extraccion inexistente.

## Umbrales exactos

- Superior: `>= 4.7`
- Alto: `>= 4.0` y `< 4.7`
- Basico: `>= 3.3` y `< 4.0`
- Bajo: `>= 1.0` y `< 3.3`
- Alerta baja por asignatura: `< 3.3`
- Alerta critica por asignatura: `< 2.5`

## Estandares de implementacion

1. Usar Python con `pandas` y `openpyxl`.
2. Separar carga, validacion, analisis y exportacion en modulos distintos.
3. Documentar publicamente las funciones clave.
4. Preferir errores explicitos y mensajes auditables.
5. Mantener el comando principal en `python -m academic_consolidator`.
