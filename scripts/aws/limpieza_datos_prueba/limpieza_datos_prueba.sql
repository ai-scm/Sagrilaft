-- Limpieza de datos de prueba del Portal Interno SAGRILAFT (P21).
-- Borra expedientes, accesos, historial y consultas de listas.
-- NO toca: Keycloak (misma base y esquema public), alembic_version,
-- catálogo de listas (fuente_lista, version_fuente, registro_lista, importaciones) ni politica_listas.
-- TRUNCATE no dispara los triggers FOR EACH ROW de inmutabilidad/auditoría.
-- Ensayo: dejar ROLLBACK al final. Ejecución real: cambiar ROLLBACK por COMMIT.

\set ON_ERROR_STOP on
BEGIN;

CREATE TEMP TABLE antes AS
SELECT 'kc_user_entity' t, count(*) n FROM user_entity
UNION ALL SELECT 'kc_user_group_membership', count(*) FROM user_group_membership
UNION ALL SELECT 'kc_credential', count(*) FROM credential
UNION ALL SELECT 'fuente_lista', count(*) FROM fuente_lista
UNION ALL SELECT 'version_fuente', count(*) FROM version_fuente
UNION ALL SELECT 'registro_lista', count(*) FROM registro_lista
UNION ALL SELECT 'politica_listas', count(*) FROM politica_listas;

SELECT 'formularios' t, count(*) FROM formularios
UNION ALL SELECT 'accesos_manuales', count(*) FROM accesos_manuales
UNION ALL SELECT 'documentos_adjuntos', count(*) FROM documentos_adjuntos
UNION ALL SELECT 'eventos_formulario', count(*) FROM eventos_formulario
UNION ALL SELECT 'consulta_lista', count(*) FROM consulta_lista
UNION ALL SELECT 'grupo_consulta_lista', count(*) FROM grupo_consulta_lista;

-- Sin CASCADE: si alguna tabla dependiente no está en la lista, falla en vez de borrar de más.
TRUNCATE TABLE
    borrador_consulta, coincidencia_lista, consulta_fuente, evento_consulta,
    evidencia_consulta, hallazgo_proveedor, progreso_consulta_externa,
    revision_cumplimiento, trabajo_consulta, consulta_lista, grupo_consulta_lista,
    accesos_manuales, contactos, documentos_adjuntos, eventos_formulario,
    resultados_validacion, formulario_alertas_inconsistencia,
    formulario_accionistas, formulario_beneficiarios_finales,
    formulario_clasificacion_tributaria, formulario_cuentas_pago,
    formulario_junta_directiva, formulario_persona_natural,
    formulario_referencias_bancarias_declaradas, formulario_referencias_comerciales,
    formulario_tipos_transaccion, formularios
RESTART IDENTITY;

-- Guardia: Keycloak y catálogo intactos; si no, aborta.
DO $$
DECLARE r record; actual bigint;
BEGIN
  FOR r IN SELECT * FROM antes LOOP
    EXECUTE format('SELECT count(*) FROM %I', regexp_replace(r.t, '^kc_', '')) INTO actual;
    IF actual <> r.n THEN RAISE EXCEPTION 'Cambió % (% -> %)', r.t, r.n, actual; END IF;
  END LOOP;
END $$;

SELECT * FROM antes;
ROLLBACK;
