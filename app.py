import json
import os
import re

import bcrypt
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from psycopg import connect, errors

load_dotenv()

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://postgres:1234@localhost:54869/luta_danca')


def get_connection():
    return connect(DATABASE_URL)


def ensure_forum_tables():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS foro_publicaciones (
                    id BIGSERIAL PRIMARY KEY,
                    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                    mensaje TEXT NOT NULL,
                    hashtags TEXT[] NOT NULL DEFAULT '{}',
                    creado_en TIMESTAMP NOT NULL DEFAULT NOW(),
                    actualizado_en TIMESTAMP NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS foro_likes (
                    id BIGSERIAL PRIMARY KEY,
                    post_id BIGINT NOT NULL REFERENCES foro_publicaciones(id) ON DELETE CASCADE,
                    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                    creado_en TIMESTAMP NOT NULL DEFAULT NOW(),
                    UNIQUE(post_id, usuario_id)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS foro_respuestas (
                    id BIGSERIAL PRIMARY KEY,
                    post_id BIGINT NOT NULL REFERENCES foro_publicaciones(id) ON DELETE CASCADE,
                    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                    mensaje TEXT NOT NULL,
                    creado_en TIMESTAMP NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS notificaciones (
                    id BIGSERIAL PRIMARY KEY,
                    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                    titulo TEXT NOT NULL,
                    mensaje TEXT NOT NULL,
                    tipo TEXT NOT NULL DEFAULT 'info',
                    prioridad TEXT NOT NULL DEFAULT 'normal',
                    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                    leida BOOLEAN NOT NULL DEFAULT FALSE,
                    creado_en TIMESTAMP NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute('CREATE INDEX IF NOT EXISTS idx_foro_publicaciones_usuario_id ON foro_publicaciones(usuario_id)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_foro_publicaciones_creado_en ON foro_publicaciones(creado_en)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_foro_likes_post_id ON foro_likes(post_id)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_foro_likes_usuario_id ON foro_likes(usuario_id)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_foro_respuestas_post_id ON foro_respuestas(post_id)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_notificaciones_usuario_id ON notificaciones(usuario_id, creado_en DESC)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_notificaciones_leida ON notificaciones(leida, creado_en DESC)')
        conn.commit()
    finally:
        conn.close()


ensure_forum_tables()


@app.route('/')
def root():
    return send_from_directory('.', 'login.html')


@app.route('/health')
def health():
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute('SELECT NOW()')
            now = cur.fetchone()[0]
        conn.close()
        return jsonify({"ok": True, "time": str(now)})
    except Exception as error:
        return jsonify({"ok": False, "error": str(error)}), 500


@app.route('/api/forum/posts', methods=['GET'])
def get_forum_posts():
    hashtag_filter = (request.args.get('hashtag') or '').strip().lower()
    user_id = request.args.get('user_id', type=int)

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            query = """
                SELECT fp.id, fp.usuario_id, u.nombre AS autor_nombre, fp.mensaje, fp.hashtags, fp.creado_en
                FROM foro_publicaciones fp
                JOIN usuarios u ON u.id = fp.usuario_id
            """
            params = []

            if hashtag_filter:
                query += " WHERE %s = ANY(fp.hashtags)"
                params.append(hashtag_filter)

            query += " ORDER BY fp.creado_en DESC LIMIT 100"
            cur.execute(query, params)
            rows = cur.fetchall()

            posts = []
            for row in rows:
                post_id = row[0]
                cur.execute('SELECT COUNT(*) FROM foro_likes WHERE post_id = %s', (post_id,))
                likes_count = cur.fetchone()[0]
                cur.execute('SELECT COUNT(*) FROM foro_respuestas WHERE post_id = %s', (post_id,))
                replies_count = cur.fetchone()[0]

                liked = False
                if user_id is not None:
                    cur.execute('SELECT 1 FROM foro_likes WHERE post_id = %s AND usuario_id = %s', (post_id, user_id))
                    liked = cur.fetchone() is not None

                cur.execute(
                    """
                    SELECT fr.id, fr.usuario_id, u.nombre AS autor_nombre, fr.mensaje, fr.creado_en
                    FROM foro_respuestas fr
                    JOIN usuarios u ON u.id = fr.usuario_id
                    WHERE fr.post_id = %s
                    ORDER BY fr.creado_en ASC
                    """,
                    (post_id,),
                )
                replies_rows = cur.fetchall()

                replies = [
                    {
                        "id": reply_row[0],
                        "user_id": reply_row[1],
                        "author_name": reply_row[2],
                        "message": reply_row[3],
                        "created_at": reply_row[4].isoformat() if reply_row[4] else None,
                    }
                    for reply_row in replies_rows
                ]

                posts.append({
                    "id": row[0],
                    "user_id": row[1],
                    "author_name": row[2],
                    "message": row[3],
                    "hashtags": row[4] or [],
                    "created_at": row[5].isoformat() if row[5] else None,
                    "likes_count": likes_count,
                    "liked": liked,
                    "replies": replies,
                    "replies_count": replies_count,
                })

        conn.close()
        return jsonify({"posts": posts})
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@app.route('/api/forum/posts', methods=['POST'])
def create_forum_post():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"success": False, "message": "JSON inválido"}), 400

    user_id = data.get('user_id')
    message = (data.get('message') or '').strip()

    if user_id is None:
        return jsonify({"success": False, "message": "Falta el usuario"}), 400

    if not message:
        return jsonify({"success": False, "message": "La publicación no puede estar vacía"}), 400

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute('SELECT id, nombre FROM usuarios WHERE id = %s', (user_id,))
            user = cur.fetchone()

            if not user:
                conn.close()
                return jsonify({"success": False, "message": "Usuario no encontrado"}), 404

            hashtags = [tag.lower() for tag in re.findall(r'#([A-Za-z0-9_]+)', message)]
            cur.execute(
                """
                INSERT INTO foro_publicaciones (usuario_id, mensaje, hashtags)
                VALUES (%s, %s, %s)
                RETURNING id, usuario_id, mensaje, hashtags, creado_en
                """,
                (user_id, message, hashtags),
            )
            row = cur.fetchone()
        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "post": {
                "id": row[0],
                "user_id": row[1],
                "message": row[2],
                "hashtags": row[3] or [],
                "created_at": row[4].isoformat() if row[4] else None,
                "author_name": user[1],
                "likes_count": 0,
                "liked": False,
                "replies": [],
                "replies_count": 0,
            }
        })
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@app.route('/api/forum/posts/<int:post_id>/like', methods=['POST'])
def toggle_like(post_id):
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"success": False, "message": "JSON inválido"}), 400

    user_id = data.get('user_id')
    if user_id is None:
        return jsonify({"success": False, "message": "Falta el usuario"}), 400

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute('SELECT id FROM foro_publicaciones WHERE id = %s', (post_id,))
            post = cur.fetchone()

            if not post:
                conn.close()
                return jsonify({"success": False, "message": "Publicación no encontrada"}), 404

            cur.execute('SELECT 1 FROM foro_likes WHERE post_id = %s AND usuario_id = %s', (post_id, user_id))
            existing = cur.fetchone()

            if existing:
                cur.execute('DELETE FROM foro_likes WHERE post_id = %s AND usuario_id = %s', (post_id, user_id))
                liked = False
            else:
                cur.execute('INSERT INTO foro_likes (post_id, usuario_id) VALUES (%s, %s)', (post_id, user_id))
                liked = True

            cur.execute('SELECT COUNT(*) FROM foro_likes WHERE post_id = %s', (post_id,))
            likes_count = cur.fetchone()[0]

        conn.commit()
        conn.close()

        return jsonify({"success": True, "liked": liked, "likes_count": likes_count})
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@app.route('/api/forum/posts/<int:post_id>/replies', methods=['POST'])
def create_reply(post_id):
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"success": False, "message": "JSON inválido"}), 400

    user_id = data.get('user_id')
    message = (data.get('message') or '').strip()

    if user_id is None:
        return jsonify({"success": False, "message": "Falta el usuario"}), 400

    if not message:
        return jsonify({"success": False, "message": "La respuesta no puede estar vacía"}), 400

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute('SELECT id FROM foro_publicaciones WHERE id = %s', (post_id,))
            post = cur.fetchone()

            if not post:
                conn.close()
                return jsonify({"success": False, "message": "Publicación no encontrada"}), 404

            cur.execute('SELECT id, nombre FROM usuarios WHERE id = %s', (user_id,))
            user = cur.fetchone()

            if not user:
                conn.close()
                return jsonify({"success": False, "message": "Usuario no encontrado"}), 404

            cur.execute(
                """
                INSERT INTO foro_respuestas (post_id, usuario_id, mensaje)
                VALUES (%s, %s, %s)
                RETURNING id, post_id, usuario_id, mensaje, creado_en
                """,
                (post_id, user_id, message),
            )
            row = cur.fetchone()
        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "reply": {
                "id": row[0],
                "post_id": row[1],
                "user_id": row[2],
                "author_name": user[1],
                "message": row[3],
                "created_at": row[4].isoformat() if row[4] else None,
            }
        })
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@app.route('/api/notifications', methods=['GET'])
def get_notifications():
    user_id = request.args.get('user_id', type=int)

    if user_id is None:
        return jsonify({"success": False, "message": "Falta el usuario"}), 400

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(*) FROM notificaciones WHERE usuario_id = %s', (user_id,))
            notification_count = cur.fetchone()[0]

            if notification_count == 0:
                sample_notifications = [
                    (
                        user_id,
                        'Nuevo comentario',
                        'Tu publicación recibió una respuesta nueva en el foro.',
                        'forum',
                        'normal',
                        {'pill': 'Comunidad'},
                        False,
                    ),
                    (
                        user_id,
                        'Sugerencia de entrenamiento',
                        'Revisa tus ejercicios de movilidad para esta semana.',
                        'training',
                        'normal',
                        {'pill': 'Entrenamiento'},
                        False,
                    ),
                ]
                for notification in sample_notifications:
                    serialized_notification = (
                        notification[0],
                        notification[1],
                        notification[2],
                        notification[3],
                        notification[4],
                        json.dumps(notification[5]),
                        notification[6],
                    )
                    cur.execute(
                        """
                        INSERT INTO notificaciones (usuario_id, titulo, mensaje, tipo, prioridad, metadata, leida)
                        VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                        """,
                        serialized_notification,
                    )
                conn.commit()

            cur.execute(
                """
                SELECT id, titulo, mensaje, tipo, prioridad, metadata, leida, creado_en
                FROM notificaciones
                WHERE usuario_id = %s
                ORDER BY creado_en DESC
                LIMIT 40
                """,
                (user_id,),
            )
            rows = cur.fetchall()

        conn.close()

        notifications = []
        for row in rows:
            notifications.append({
                "id": row[0],
                "title": row[1],
                "message": row[2],
                "type": row[3],
                "priority": row[4],
                "metadata": row[5] or {},
                "read": row[6],
                "created_at": row[7].isoformat() if row[7] else None,
            })

        return jsonify({"notifications": notifications})
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@app.route('/api/notifications/<int:notification_id>/read', methods=['POST'])
def mark_notification_read(notification_id):
    data = request.get_json(silent=True) or {}
    user_id = data.get('user_id')

    if user_id is None:
        return jsonify({"success": False, "message": "Falta el usuario"}), 400

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE notificaciones SET leida = TRUE WHERE id = %s AND usuario_id = %s RETURNING id",
                (notification_id, user_id),
            )
            updated = cur.fetchone()
        conn.commit()
        conn.close()

        if not updated:
            return jsonify({"success": False, "message": "Notificación no encontrada"}), 404

        return jsonify({"success": True})
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@app.route('/api/notifications/read-all', methods=['POST'])
def mark_all_notifications_read():
    data = request.get_json(silent=True) or {}
    user_id = data.get('user_id')

    if user_id is None:
        return jsonify({"success": False, "message": "Falta el usuario"}), 400

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE notificaciones SET leida = TRUE WHERE usuario_id = %s",
                (user_id,),
            )
        conn.commit()
        conn.close()

        return jsonify({"success": True})
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"success": False, "message": "JSON inválido"}), 400

    nombre = (data.get('nombre') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password')
    rol = (data.get('rol') or '').strip()
    rango = (data.get('rango') or '').strip() or None
    metodo_pago = (data.get('metodo_pago') or 'tarjeta').strip()

    if not nombre or not email or not password or not rol:
        return jsonify({"success": False, "message": "Faltan campos obligatorios"}), 400

    allowed_roles = {'alumno', 'profesor'}
    allowed_payments = {'tarjeta', 'paypal', 'transferencia'}

    if rol not in allowed_roles:
        return jsonify({"success": False, "message": "Rol inválido"}), 400

    if metodo_pago not in allowed_payments:
        return jsonify({"success": False, "message": "Método de pago inválido"}), 400

    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    estado = 'pendiente' if rol == 'profesor' else 'activo'
    rango_final = rango if rol == 'alumno' else None

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO usuarios (nombre, email, password_hash, rol, rango, metodo_pago, estado)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, nombre, email, rol, rango, metodo_pago, estado, creado_en
                """,
                (nombre, email, password_hash, rol, rango_final, metodo_pago, estado),
            )
            row = cur.fetchone()
        conn.commit()
        conn.close()

        return jsonify({"success": True, "user": {
            "id": row[0],
            "nombre": row[1],
            "email": row[2],
            "rol": row[3],
            "rango": row[4],
            "metodo_pago": row[5],
            "estado": row[6],
            "creado_en": row[7].isoformat(),
        }})
    except errors.UniqueViolation:
        return jsonify({"success": False, "message": "Ese correo ya está registrado"}), 409
    except Exception as error:
        return jsonify({"success": False, "message": "Error interno del servidor"}), 500


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"success": False, "message": "JSON inválido"}), 400

    email = (data.get('email') or '').strip().lower()
    password = data.get('password')

    if not email or not password:
        return jsonify({"success": False, "message": "Correo y contraseña son obligatorios"}), 400

    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nombre, email, password_hash, rol, rango, metodo_pago, estado, creado_en
                FROM usuarios
                WHERE email = %s
                """,
                (email,),
            )
            row = cur.fetchone()

            if not row:
                nombre = email.split('@')[0].replace('.', ' ').replace('_', ' ').strip().title() or 'Usuario'
                password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                cur.execute(
                    """
                    INSERT INTO usuarios (nombre, email, password_hash, rol, rango, metodo_pago, estado)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id, nombre, email, password_hash, rol, rango, metodo_pago, estado, creado_en
                    """,
                    (nombre, email, password_hash, 'alumno', None, 'tarjeta', 'pendiente'),
                )
                row = cur.fetchone()
                conn.commit()
            else:
                stored_hash = row[3]
                is_valid = bcrypt.checkpw(password.encode('utf-8'), stored_hash.encode('utf-8'))

                if not is_valid:
                    conn.close()
                    return jsonify({"success": False, "message": "Credenciales inválidas"}), 401

        conn.close()

        return jsonify({"success": True, "user": {
            "id": row[0],
            "nombre": row[1],
            "email": row[2],
            "rol": row[4],
            "rango": row[5],
            "metodo_pago": row[6],
            "estado": row[7],
            "creado_en": row[8].isoformat(),
        }})
    except Exception as error:
        return jsonify({"success": False, "message": "Error interno del servidor"}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5000)))
