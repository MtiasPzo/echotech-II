-- Ejecutar una vez conectado como SYSTEM al servicio XEPDB1 desde SQL Developer.
-- Esta contraseña coincide con config.json; reemplázala en ambos archivos si la cambias.
CREATE USER ECHOTECH IDENTIFIED BY "12345678";

GRANT CREATE SESSION, CREATE TABLE, CREATE SEQUENCE TO ECHOTECH;
ALTER USER ECHOTECH QUOTA UNLIMITED ON USERS;

-- Después, crea una conexión en SQL Developer con:
-- Usuario: ECHOTECH | Servicio: XEPDB1 | Host: localhost | Puerto: 1521
-- Contraseña inicial: 12345678.
