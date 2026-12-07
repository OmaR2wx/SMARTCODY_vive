from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from flask_login import (LoginManager,UserMixin,login_user,login_required,logout_user,current_user)
from werkzeug.security import (generate_password_hash,check_password_hash)


app = Flask(__name__)

app.secret_key = "smartcody"


# =====================================
# CONFIGURAR FLASK-LOGIN
# =====================================

login_manager = LoginManager()
login_manager.init_app(app)

login_manager.login_view = "login"


# =====================================
# CLASE DE USUARIO
# =====================================

class Usuario(UserMixin):

    def __init__(self, id, nombre_completo, correo,
                 telefono, direccion, contrasena):

        self.id = id
        self.nombre_completo = nombre_completo
        self.correo = correo
        self.telefono = telefono
        self.direccion = direccion
        self.contrasena = contrasena

# BUSCAR USUARIO POR ID

@login_manager.user_loader
def cargar_usuario(user_id):

    conexion = sqlite3.connect("datos_personales.db")
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT * FROM datos_personales
        WHERE id = ?
    """, (user_id,))

    datos = cursor.fetchone()

    conexion.close()

    if datos:
        return Usuario(
            datos[0],
            datos[1],
            datos[2],
            datos[3],
            datos[4],
            datos[5]
        )

    return None


# =====================================
# CREAR BASES DE DATOS
# =====================================

def crearBD():

    # BASE DE DATOS DE DATOS PERSONALES

    conexion = sqlite3.connect("datos_personales.db")
    cursor = conexion.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS datos_personales(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_completo TEXT NOT NULL,
            correo TEXT NOT NULL,
            telefono TEXT NOT NULL,
            direccion TEXT NOT NULL,
            contrasena TEXT NOT NULL
        )
    """)

    conexion.commit()
    conexion.close()

    # BASE DE DATOS DEL BLOG DE NOTAS

    conexion = sqlite3.connect("notas.db")
    cursor = conexion.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            nota TEXT NOT NULL,
            usuario_id INTEGER
        )
    """)

    # Revisar si la columna usuario_id ya existe
    cursor.execute("PRAGMA table_info(notas)")
    columnas = [columna[1] for columna in cursor.fetchall()]

    if "usuario_id" not in columnas:
        cursor.execute("ALTER TABLE notas ADD COLUMN usuario_id INTEGER")

    conexion.commit()
    conexion.close()

# REORDENAR LOS ID DE LAS NOTAS


def reordenar_notas():

    conexion = sqlite3.connect("notas.db")
    cursor = conexion.cursor()

    # Obtener todas las notas ordenadas por ID
    cursor.execute("""
        SELECT id FROM notas
        ORDER BY id ASC
    """)

    notas = cursor.fetchall()

    # Desactivar temporalmente las claves foráneas
    cursor.execute("PRAGMA foreign_keys = OFF")

    # Crear una tabla temporal
    cursor.execute("""
        CREATE TEMP TABLE notas_temporal (
            nuevo_id INTEGER,
            id_anterior INTEGER
        )
    """)

    for nuevo_id, nota in enumerate(notas, start=1):

        cursor.execute("""
            INSERT INTO notas_temporal
            VALUES (?, ?)
        """, (nuevo_id, nota[0]))

    # Actualizar los identificadores
    cursor.execute("""
        UPDATE notas
        SET id = (
            SELECT nuevo_id
            FROM notas_temporal
            WHERE id_anterior = notas.id
        )
    """)

    # Reiniciar el contador AUTOINCREMENT
    cursor.execute("""
        DELETE FROM sqlite_sequence
        WHERE name = 'notas'
    """)

    cursor.execute("""
        INSERT INTO sqlite_sequence (name, seq)
        SELECT 'notas', COALESCE(MAX(id), 0)
        FROM notas
    """)

    cursor.execute("DROP TABLE notas_temporal")

    conexion.commit()
    conexion.close()


# =====================================
# MENU PRINCIPAL
# =====================================

@app.route("/")
def inicio():

    return render_template("Menu.html")


# =====================================
# REGISTRO DE USUARIOS
# =====================================

@app.route("/Sesion")
def Sesion():

    return render_template("inicioSesion.html")


@app.route("/guardar_datos", methods=["POST"])
def guardar_datos():

    nombre = request.form["nombre_completo"]
    correo = request.form["correo"]
    telefono = request.form["telefono"]
    direccion = request.form["direccion"]
    contrasena = request.form["contrasena"]

    conexion = sqlite3.connect("datos_personales.db")
    cursor = conexion.cursor()

    # Comprobar si el correo ya está registrado

    cursor.execute("""
        SELECT id FROM datos_personales
        WHERE correo = ?
    """, (correo,))

    usuario_existente = cursor.fetchone()

    if usuario_existente:

        conexion.close()

        flash("Este correo ya está registrado.", "error")

        return redirect(url_for("Sesion"))

    # Encriptar contraseña

    contrasena_segura = generate_password_hash(contrasena)

    # Guardar nuevo usuario

    cursor.execute("""
        INSERT INTO datos_personales
        (nombre_completo, correo, telefono, direccion, contrasena)
        VALUES (?, ?, ?, ?, ?)
    """, (
        nombre,
        correo,
        telefono,
        direccion,
        contrasena_segura
    ))

    conexion.commit()
    conexion.close()

    flash("Registro exitoso. Ahora inicia sesión.", "success")

    return redirect(url_for("login"))


# =====================================
# INICIO DE SESION
# =====================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("perfil"))

    if request.method == "POST":

        correo = request.form["correo"]
        contrasena = request.form["contrasena"]

        conexion = sqlite3.connect("datos_personales.db")
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT * FROM datos_personales
            WHERE correo = ?
        """, (correo,))

        datos = cursor.fetchone()

        conexion.close()

        if datos:

            contrasena_guardada = datos[5]

            try:
                contrasena_correcta = check_password_hash(
                    contrasena_guardada,
                    contrasena
                )
            except (ValueError, TypeError):
                contrasena_correcta = False

            if not contrasena_correcta and contrasena_guardada == contrasena:

                contrasena_correcta = True

                nueva_contrasena = generate_password_hash(contrasena)

                conexion = sqlite3.connect("datos_personales.db")
                cursor = conexion.cursor()

                cursor.execute("""
                    UPDATE datos_personales
                    SET contrasena = ?
                    WHERE id = ?
                """, (nueva_contrasena, datos[0]))

                conexion.commit()
                conexion.close()

            if contrasena_correcta:

                usuario = Usuario(
                    datos[0],
                    datos[1],
                    datos[2],
                    datos[3],
                    datos[4],
                    datos[5]
                )

                login_user(usuario)

                flash("¡Bienvenido a SmartCody!", "success")

                return redirect(url_for("perfil"))

        flash("Correo o contraseña incorrectos.", "error")

    return render_template("login.html")


# =====================================
# PERFIL DEL USUARIO
# =====================================

@app.route("/perfil")
@login_required
def perfil():

    # current_user contiene los datos
    # de la persona que inició sesión

    return render_template("perfil.html")


# =====================================
# CERRAR SESION
# =====================================

@app.route("/cerrar_sesion")
@login_required
def cerrar_sesion():

    logout_user()

    flash("Has cerrado sesión correctamente.", "success")

    return redirect(url_for("login"))


# =====================================
# DEPORTIVO
# =====================================

@app.route("/Deportivo")
def Deportivo():

    return render_template("deportivo.html")


# =====================================
# DIETAS
# =====================================

@app.route("/Dietas")
def Dietas():

    return render_template("dietas.html")


# =====================================
# ANTIDROGAS
# =====================================

@app.route("/antiD")
def antiD():

    return render_template("antiD.html")


# =====================================
# BLOG DE NOTAS
# =====================================

@app.route("/Blog")
@login_required
def Blog():

    conexion = sqlite3.connect("notas.db")
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT * FROM notas
        WHERE usuario_id = ?
        ORDER BY fecha DESC, id DESC
    """, (current_user.id,))

    notas = cursor.fetchall()

    conexion.close()

    return render_template("blognotas.html", notas=notas)

@app.route("/agregar_nota", methods=["POST"])
@login_required
def agregar_nota():

    fecha = request.form["fecha"]
    nota = request.form["nota"]

    conexion = sqlite3.connect("notas.db")
    cursor = conexion.cursor()

    cursor.execute("""
        INSERT INTO notas (fecha, nota, usuario_id)
        VALUES (?, ?, ?)
    """, (fecha, nota, current_user.id))

    conexion.commit()
    conexion.close()

    return redirect(url_for("Blog"))




# =====================================
# ELIMINAR NOTAS
# =====================================

@app.route("/eliminar_nota/<int:id>", methods=["POST"])
@login_required
def eliminar_nota(id):

    conexion = sqlite3.connect("notas.db")
    cursor = conexion.cursor()

    cursor.execute("""
        DELETE FROM notas
        WHERE id = ? AND usuario_id = ?
    """, (id, current_user.id))

    conexion.commit()
    conexion.close()

    return redirect(url_for("Blog"))


if __name__ == "__main__":

    crearBD()

    app.run(debug=True)
