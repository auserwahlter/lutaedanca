CREATE TABLE usuarios (
    id BIGSERIAL PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    email VARCHAR(180) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol VARCHAR(20) NOT NULL CHECK (rol IN ('alumno', 'profesor')),
    rango VARCHAR(40),
    metodo_pago VARCHAR(30) NOT NULL DEFAULT 'tarjeta'
        CHECK (metodo_pago IN ('tarjeta', 'paypal', 'transferencia')),
    estado VARCHAR(20) NOT NULL DEFAULT 'activo'
        CHECK (estado IN ('activo', 'pendiente', 'rechazado')),
    creado_en TIMESTAMP NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_usuarios_email ON usuarios(email);
CREATE INDEX idx_usuarios_rol ON usuarios(rol);

CREATE TABLE IF NOT EXISTS foro_publicaciones (
    id BIGSERIAL PRIMARY KEY,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    mensaje TEXT NOT NULL,
    hashtags TEXT[] NOT NULL DEFAULT '{}',
    creado_en TIMESTAMP NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_foro_publicaciones_usuario_id ON foro_publicaciones(usuario_id);
CREATE INDEX idx_foro_publicaciones_creado_en ON foro_publicaciones(creado_en DESC);

INSERT INTO usuarios (nombre, email, password_hash, rol, rango, metodo_pago, estado)
VALUES (
    'Benjamin Barrett',
    'kirbenja8@gmail.com',
    '$2b$12$hashseguroaqui',
    'alumno',
    'faixa azul',
    'tarjeta',
    'activo'
);
INSERT INTO usuarios (nombre, email, password_hash, rol, rango, metodo_pago, estado)
VALUES (
    'Carlos Ruiz',
    'carlos@correo.com',
    '$2b$12$hashseguroaqui',
    'profesor',
    NULL,
    'paypal',
    'pendiente'
);