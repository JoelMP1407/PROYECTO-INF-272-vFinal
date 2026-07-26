

SELECT pe.ci,
       pe.nombre || ' ' || pe.paterno || ' ' || pe.materno AS nombre_completo,
       fp.fono
FROM PERSONA pe
JOIN TRABAJADOR t ON t.ci = pe.ci
JOIN FONO_PERSONA fp ON fp.ci = pe.ci
ORDER BY pe.ci;



SELECT t.ci,
       pe.nombre || ' ' || pe.paterno AS nombre,
       t.sueldo,
       CASE
           WHEN i.ci IS NOT NULL THEN 'INSTRUCTOR'
           WHEN r.ci IS NOT NULL THEN 'RECEPCIONISTA'
           WHEN m.ci IS NOT NULL THEN 'MANTENIMIENTO'
           ELSE 'SIN CARGO ESPECIFICO'
       END AS cargo
FROM TRABAJADOR t
JOIN PERSONA pe ON pe.ci = t.ci
JOIN INSTRUCTOR i ON i.ci = t.ci
WHERE t.sueldo > (SELECT AVG(sueldo) FROM TRABAJADOR)
ORDER BY t.sueldo DESC;


SELECT t.ci,
       pe.nombre || ' ' || pe.paterno AS nombre,
       t.entrada,
       t.salida
FROM TRABAJADOR t
JOIN PERSONA pe ON pe.ci = t.ci
WHERE t.entrada BETWEEN '07:00' AND '10:00'
  AND t.salida  BETWEEN '15:00' AND '19:00'
ORDER BY t.entrada;

SELECT sexo, rango_edad, COUNT(*) AS cantidad
FROM (
    SELECT pe.sexo,
           CASE
               WHEN TRUNC(MONTHS_BETWEEN(SYSDATE, pe.fecha_nac) / 12) < 18 THEN 'Menor de 18'
               WHEN TRUNC(MONTHS_BETWEEN(SYSDATE, pe.fecha_nac) / 12) BETWEEN 18 AND 25 THEN '18-25'
               WHEN TRUNC(MONTHS_BETWEEN(SYSDATE, pe.fecha_nac) / 12) BETWEEN 26 AND 35 THEN '26-35'
               WHEN TRUNC(MONTHS_BETWEEN(SYSDATE, pe.fecha_nac) / 12) BETWEEN 36 AND 50 THEN '36-50'
               ELSE 'Mayor de 50'
           END AS rango_edad
    FROM PERSONA pe
)
GROUP BY sexo, rango_edad
ORDER BY sexo, rango_edad;

SELECT u.id_usuario,
       u.username,
       u.rol,
       pe.nombre || ' ' || pe.paterno AS nombre_persona
FROM USUARIO u
JOIN PERSONA pe ON pe.ci = u.ci
WHERE u.activo = 1
ORDER BY u.rol, u.username;

SELECT t.ci,
       pe.nombre || ' ' || pe.paterno AS nombre,
       pe.fecha_nac
FROM TRABAJADOR t
JOIN PERSONA pe ON pe.ci = t.ci
WHERE TO_CHAR(pe.fecha_nac, 'MM') = TO_CHAR(SYSDATE, 'MM')
ORDER BY TO_CHAR(pe.fecha_nac, 'DD');

SELECT *
FROM (
    SELECT t.ci,
           pe.nombre || ' ' || pe.paterno AS nombre,
           t.sueldo
    FROM TRABAJADOR t
    JOIN PERSONA pe ON pe.ci = t.ci
    ORDER BY t.sueldo DESC
)
WHERE ROWNUM <= 5;


CREATE TABLE HIST_SUELDOS (
    id_hist         NUMBER PRIMARY KEY,
    ci              NUMBER,
    sueldo_anterior NUMBER,
    sueldo_nuevo    NUMBER,
    porcentaje      NUMBER,
    fecha_cambio    DATE DEFAULT SYSDATE
);



CREATE OR REPLACE PROCEDURE registrar_trabajador(
    p_ci        IN NUMBER,
    p_nombre    IN VARCHAR2,
    p_paterno   IN VARCHAR2,
    p_materno   IN VARCHAR2,
    p_fecha_nac IN DATE,
    p_sexo      IN CHAR,
    p_entrada   IN VARCHAR2,
    p_salida    IN VARCHAR2,
    p_sueldo    IN NUMBER,
    p_fono      IN NUMBER
) IS
    v_id_fono NUMBER;
BEGIN
    INSERT INTO PERSONA (ci, nombre, paterno, materno, fecha_nac, sexo)
    VALUES (p_ci, p_nombre, p_paterno, p_materno, p_fecha_nac, p_sexo);

    INSERT INTO TRABAJADOR (ci, entrada, salida, sueldo)
    VALUES (p_ci, p_entrada, p_salida, p_sueldo);

    SELECT NVL(MAX(id_fono_persona), 0) + 1 INTO v_id_fono FROM FONO_PERSONA;

    INSERT INTO FONO_PERSONA (id_fono_persona, ci, fono)
    VALUES (v_id_fono, p_ci, p_fono);

    DBMS_OUTPUT.PUT_LINE('Trabajador registrado con CI: ' || p_ci);
EXCEPTION
    WHEN OTHERS THEN
        DBMS_OUTPUT.PUT_LINE('Error al registrar el trabajador.');
END;



CREATE OR REPLACE PROCEDURE modificar_sueldo(
    p_ci         IN NUMBER,
    p_porcentaje IN NUMBER
) IS
    v_sueldo_actual TRABAJADOR.sueldo%TYPE;
    v_sueldo_nuevo  NUMBER;
    v_id_hist       NUMBER;
BEGIN
    SELECT sueldo INTO v_sueldo_actual
    FROM TRABAJADOR
    WHERE ci = p_ci;

    v_sueldo_nuevo := v_sueldo_actual * (1 + p_porcentaje / 100);

    UPDATE TRABAJADOR
    SET sueldo = v_sueldo_nuevo
    WHERE ci = p_ci;

    SELECT NVL(MAX(id_hist), 0) + 1 INTO v_id_hist FROM HIST_SUELDOS;

    INSERT INTO HIST_SUELDOS (id_hist, ci, sueldo_anterior, sueldo_nuevo, porcentaje)
    VALUES (v_id_hist, p_ci, v_sueldo_actual, v_sueldo_nuevo, p_porcentaje);

    DBMS_OUTPUT.PUT_LINE('Sueldo actualizado de ' || v_sueldo_actual || ' a ' || v_sueldo_nuevo);
EXCEPTION
    WHEN NO_DATA_FOUND THEN
        DBMS_OUTPUT.PUT_LINE('No existe un trabajador con ese CI.');
END;





CREATE OR REPLACE FUNCTION FN_GANANCIA_MEMBRESIAS(p_anio NUMBER, p_mes NUMBER)
RETURN NUMBER IS
    v_total NUMBER := 0;
BEGIN
    SELECT NVL(SUM(m.precio), 0) INTO v_total
    FROM PAGA p
    JOIN MEMBRESIA m ON p.id_membresia = m.id_membresia
    WHERE EXTRACT(YEAR FROM p.fecha_ini) = p_anio
      AND EXTRACT(MONTH FROM p.fecha_ini) = p_mes;
    RETURN v_total;
END;


CREATE OR REPLACE FUNCTION FN_GANANCIA_VENTAS(p_anio NUMBER, p_mes NUMBER)
RETURN NUMBER IS
    v_total NUMBER := 0;
BEGIN
    SELECT NVL(SUM(s.precio), 0) INTO v_total
    FROM VENDE v
    JOIN SUPLEMENTO s ON v.id_suplemento = s.id_suplemento
    WHERE EXTRACT(YEAR FROM v.fecha_venta) = p_anio
      AND EXTRACT(MONTH FROM v.fecha_venta) = p_mes;
    RETURN v_total;
END;


CREATE OR REPLACE FUNCTION FN_GANANCIA_SESIONES(p_anio NUMBER, p_mes NUMBER)
RETURN NUMBER IS
    v_total NUMBER := 0;
BEGIN
    SELECT NVL(SUM(o.costo), 0) INTO v_total
    FROM OFRECE_SESION o
    WHERE EXTRACT(YEAR FROM o.fecha) = p_anio
      AND EXTRACT(MONTH FROM o.fecha) = p_mes;
    RETURN v_total;
END;


CREATE OR REPLACE FUNCTION FN_GANANCIA_TOTAL_MES(p_anio NUMBER, p_mes NUMBER)
RETURN NUMBER IS
BEGIN
    RETURN FN_GANANCIA_MEMBRESIAS(p_anio, p_mes)
         + FN_GANANCIA_VENTAS(p_anio, p_mes)
         + FN_GANANCIA_SESIONES(p_anio, p_mes);
END;




CREATE OR REPLACE FUNCTION total_planilla_sueldos RETURN NUMBER IS
    v_total NUMBER;
BEGIN
    SELECT NVL(SUM(sueldo), 0) INTO v_total FROM TRABAJADOR;
    RETURN v_total;
END;




DECLARE
    CURSOR c_turnos IS
        SELECT
            CASE
                WHEN t.entrada BETWEEN '05:00' AND '11:59' THEN 'Manana'
                WHEN t.entrada BETWEEN '12:00' AND '17:59' THEN 'Tarde'
                ELSE 'Noche'
            END AS turno,
            t.sueldo
        FROM TRABAJADOR t;

    TYPE t_totales IS TABLE OF NUMBER INDEX BY VARCHAR2(10);
    v_totales t_totales;
    v_turno   VARCHAR2(10);
BEGIN
    FOR reg IN c_turnos LOOP
        v_turno := reg.turno;
        IF v_totales.EXISTS(v_turno) THEN
            v_totales(v_turno) := v_totales(v_turno) + reg.sueldo;
        ELSE
            v_totales(v_turno) := reg.sueldo;
        END IF;
    END LOOP;

    v_turno := v_totales.FIRST;
    WHILE v_turno IS NOT NULL LOOP
        DBMS_OUTPUT.PUT_LINE('Turno: ' || v_turno || ' - Masa salarial: ' || v_totales(v_turno));
        v_turno := v_totales.NEXT(v_turno);
    END LOOP;
END;


DECLARE
    CURSOR c_directorio IS
        SELECT pe.ci,
               pe.nombre || ' ' || pe.paterno || ' ' || NVL(pe.materno, '') AS nombre_completo,
               fp.fono
        FROM PERSONA pe
        JOIN FONO_PERSONA fp ON fp.ci = pe.ci
        ORDER BY pe.paterno, pe.nombre;
BEGIN
    FOR reg IN c_directorio LOOP
        DBMS_OUTPUT.PUT_LINE(reg.nombre_completo || ' - Tel: ' || reg.fono);
    END LOOP;
END;




DECLARE
    CURSOR c_trabajadores IS
        SELECT ci, sueldo FROM TRABAJADOR;

    v_promedio NUMBER;
    v_bono     NUMBER := 0.05;
    v_id_hist  NUMBER;
BEGIN
    SELECT AVG(sueldo) INTO v_promedio FROM TRABAJADOR;

    FOR reg IN c_trabajadores LOOP
        IF reg.sueldo < v_promedio THEN
            UPDATE TRABAJADOR
            SET sueldo = reg.sueldo * (1 + v_bono)
            WHERE ci = reg.ci;

            SELECT NVL(MAX(id_hist), 0) + 1 INTO v_id_hist FROM HIST_SUELDOS;

            INSERT INTO HIST_SUELDOS (id_hist, ci, sueldo_anterior, sueldo_nuevo, porcentaje)
            VALUES (v_id_hist, reg.ci, reg.sueldo, reg.sueldo * (1 + v_bono), v_bono * 100);
        END IF;
    END LOOP;

    COMMIT;
END;



DECLARE
    CURSOR c_sin_telefono IS
        SELECT pe.ci, pe.nombre, pe.paterno
        FROM PERSONA pe
        WHERE NOT EXISTS (
            SELECT 1 FROM FONO_PERSONA fp WHERE fp.ci = pe.ci
        );
BEGIN
    FOR reg IN c_sin_telefono LOOP
        DBMS_OUTPUT.PUT_LINE('Sin telefono -> CI: ' || reg.ci ||
                              ' Nombre: ' || reg.nombre || ' ' || reg.paterno);
    END LOOP;
END;



CREATE OR REPLACE TRIGGER trg_chk_sueldo_minimo
BEFORE INSERT OR UPDATE OF sueldo ON TRABAJADOR
FOR EACH ROW
DECLARE
    v_salario_minimo NUMBER := 2500;
BEGIN
    IF :NEW.sueldo IS NULL OR :NEW.sueldo < v_salario_minimo THEN
        RAISE_APPLICATION_ERROR(-20010, 'El sueldo no puede ser menor al salario minimo.');
    END IF;
END;

CREATE TABLE AUDITORIA_HORARIO (
    id_auditoria NUMBER PRIMARY KEY,
    ci           NUMBER,
    entrada_ant  VARCHAR2(10),
    entrada_nue  VARCHAR2(10),
    salida_ant   VARCHAR2(10),
    salida_nue   VARCHAR2(10),
    fecha_cambio DATE DEFAULT SYSDATE
);

CREATE OR REPLACE TRIGGER trg_audit_cambio_horario
AFTER UPDATE OF entrada, salida ON TRABAJADOR
FOR EACH ROW
DECLARE
    v_id_auditoria NUMBER;
BEGIN
    SELECT NVL(MAX(id_auditoria), 0) + 1 INTO v_id_auditoria FROM AUDITORIA_HORARIO;

    INSERT INTO AUDITORIA_HORARIO (id_auditoria, ci, entrada_ant, entrada_nue, salida_ant, salida_nue)
    VALUES (v_id_auditoria, :OLD.ci, :OLD.entrada, :NEW.entrada, :OLD.salida, :NEW.salida);
END;

UPDATE TRABAJADOR SET entrada = '09:30' WHERE ci = 2001;
SELECT * FROM AUDITORIA_HORARIO