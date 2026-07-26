

CREATE ROLE rol_admin;
CREATE ROLE rol_instructor;
CREATE ROLE rol_recepcionista;
CREATE ROLE rol_mantenimiento;
CREATE ROLE rol_cliente;


GRANT SELECT, INSERT, UPDATE, DELETE ON PERSONA                    TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON FONO_PERSONA               TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON TRABAJADOR                 TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON INSTRUCTOR                 TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON MANTENIMIENTO              TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON MATERIAL_MANTENIMIENTO     TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON RECEPCIONISTA              TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON CLIENTE                    TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON AREA                       TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON MEMBRESIA                  TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON PAGA                       TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON MAQUINA                    TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON ACTIVIDAD                  TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON ORGANIZA                   TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON CASILLERO                  TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON CONDICION_MEDICA_CLIENTE   TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON SUPLEMENTO                 TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON COMPRA                     TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON VENDE                      TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON OFRECE_SESION              TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON MANTIENE                   TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON ASISTE                     TO rol_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON USUARIO                    TO rol_admin;
GRANT CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE TO rol_admin;


GRANT SELECT, UPDATE               ON INSTRUCTOR TO rol_instructor;
GRANT SELECT                       ON CLIENTE     TO rol_instructor;
GRANT SELECT                       ON AREA        TO rol_instructor;
GRANT SELECT                       ON MAQUINA     TO rol_instructor;
GRANT SELECT, INSERT, UPDATE, DELETE ON ACTIVIDAD TO rol_instructor;
GRANT SELECT, INSERT, UPDATE, DELETE ON ORGANIZA  TO rol_instructor;
GRANT SELECT, INSERT, UPDATE, DELETE ON ASISTE    TO rol_instructor;


GRANT SELECT, INSERT, UPDATE, DELETE ON PERSONA        TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON FONO_PERSONA   TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON CLIENTE        TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON MEMBRESIA      TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON PAGA           TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON CASILLERO      TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON SUPLEMENTO     TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON COMPRA         TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON VENDE          TO rol_recepcionista;
GRANT SELECT, INSERT, UPDATE, DELETE ON OFRECE_SESION  TO rol_recepcionista;
GRANT SELECT                       ON AREA             TO rol_recepcionista;
GRANT SELECT                       ON MAQUINA          TO rol_recepcionista;
GRANT SELECT                       ON ACTIVIDAD        TO rol_recepcionista;
GRANT SELECT                       ON INSTRUCTOR       TO rol_recepcionista;


GRANT SELECT, INSERT, UPDATE, DELETE ON MATERIAL_MANTENIMIENTO TO rol_mantenimiento;
GRANT SELECT, INSERT, UPDATE, DELETE ON MANTIENE               TO rol_mantenimiento;
GRANT SELECT                       ON AREA                     TO rol_mantenimiento;
GRANT SELECT                       ON MAQUINA                  TO rol_mantenimiento;


GRANT SELECT ON PERSONA                  TO rol_cliente;
GRANT SELECT ON CLIENTE                  TO rol_cliente;
GRANT SELECT ON PAGA                     TO rol_cliente;
GRANT SELECT ON CASILLERO                TO rol_cliente;
GRANT SELECT ON COMPRA                   TO rol_cliente;
GRANT SELECT ON ASISTE                   TO rol_cliente;
GRANT SELECT ON OFRECE_SESION            TO rol_cliente;
GRANT SELECT ON CONDICION_MEDICA_CLIENTE TO rol_cliente;
GRANT SELECT ON MEMBRESIA                TO rol_cliente;
GRANT SELECT ON SUPLEMENTO               TO rol_cliente;
GRANT SELECT ON ACTIVIDAD                TO rol_cliente;
GRANT SELECT ON AREA                     TO rol_cliente;
GRANT SELECT ON MAQUINA                  TO rol_cliente;


CREATE USER demo_admin          IDENTIFIED BY "A12%$%BGfdas";
CREATE USER demo_instructor     IDENTIFIED BY "AUSH16$%&asd";
CREATE USER demo_recepcionista  IDENTIFIED BY "dasjiYD628$%";
CREATE USER demo_mantenimiento  IDENTIFIED BY "uh(aUIH&8731";
CREATE USER demo_cliente        IDENTIFIED BY "87HIShydas%&";
GRANT CONNECT TO demo_admin, demo_instructor, demo_recepcionista, demo_mantenimiento, demo_cliente;
GRANT rol_admin          TO demo_admin;
GRANT rol_instructor     TO demo_instructor;
GRANT rol_recepcionista  TO demo_recepcionista;
GRANT rol_mantenimiento  TO demo_mantenimiento;
GRANT rol_cliente        TO demo_cliente;


