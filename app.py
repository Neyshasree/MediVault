
import os
import re
import uuid
import secrets

import fitz
import pytesseract
import qrcode
import mysql.connector

from io import BytesIO
from html import escape
from flask import send_file
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
from ai_chat_engine import generate_ai_response
from datetime import datetime, date
from PIL import Image, ImageOps, ImageEnhance, ImageFilter

from medical_explanations import (
    explain_medical_term,
    detect_medical_results,
    detect_reference_ranges,
    compare_medical_results
)

from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, send_from_directory, abort
)

app = Flask(__name__)

app.secret_key = os.environ.get(
    "MEDIVAULT_SECRET_KEY",
    "change-this-development-secret"
)

app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "uploads"
)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}

# Tesseract OCR executable
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

def get_db_connection():

    db_password = os.environ.get("MEDIVAULT_DB_PASSWORD")

    if not db_password:
        raise RuntimeError(
            "MEDIVAULT_DB_PASSWORD environment variable is not set."
        )

    return mysql.connector.connect(
        host="localhost",
        user="root",
        password=db_password,
        database="medivault_db"
    )


def close_database(cursor, connection):

    if cursor:
        cursor.close()

    if connection and connection.is_connected():
        connection.close()

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )

def preprocess_image(image):
    """
    Prepare medical report images to improve OCR accuracy.
    """

    # Correct image orientation using EXIF information
    image = ImageOps.exif_transpose(image)

    # Convert to RGB
    image = image.convert("RGB")

    # Increase resolution for small images
    width, height = image.size

    if width < 2000:
        new_width = 2000
        new_height = int(height * (new_width / width))

        image = image.resize(
            (new_width, new_height),
            Image.Resampling.LANCZOS
        )

    # Convert to grayscale
    image = ImageOps.grayscale(image)

    # Improve contrast
    image = ImageOps.autocontrast(image)
    image = ImageEnhance.Contrast(image).enhance(1.8)

    # Sharpen the text
    image = image.filter(ImageFilter.SHARPEN)

    return image


def extract_image_text(image):
    image = ImageOps.exif_transpose(image)
    image = image.convert("RGB")

    # Enlarge small images
    if image.width < 2000:
        new_height = int(image.height * (2000 / image.width))
        image = image.resize(
            (2000, new_height),
            Image.Resampling.LANCZOS
        )

    # Improve readability
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)
    image = ImageEnhance.Contrast(image).enhance(2)
    image = image.filter(ImageFilter.SHARPEN)

    # Try two OCR modes
    text1 = pytesseract.image_to_string(
        image,
        lang="eng",
        config="--oem 3 --psm 6"
    )

    text2 = pytesseract.image_to_string(
        image,
        lang="eng",
        config="--oem 3 --psm 11"
    )

    return max([text1, text2], key=lambda x: len(x.strip()))


def extract_text_from_file(file_path):
    extension = file_path.rsplit(".", 1)[-1].lower()

    if extension in ["jpg", "jpeg", "png"]:
        with Image.open(file_path) as image:
            extracted_text = extract_image_text(image)

        print("OCR extracted characters:", len(extracted_text.strip()))
        print("OCR preview:", extracted_text[:500])

        return extracted_text.strip()

    elif extension == "pdf":
        # Keep your existing PDF extraction code here.
        pass

    else:
        raise ValueError("Unsupported file format")
    
def extract_text_from_file(file_path):

    if not os.path.isfile(file_path):
        raise FileNotFoundError(
            f"Medical report file not found: {file_path}"
        )

    file_extension = os.path.splitext(file_path)[1].lower()

    print("\n========== OCR EXTRACTION DEBUG ==========")
    print("File:", file_path)
    print("Extension:", file_extension)

    extracted_text = ""

    if file_extension == ".pdf":

        extracted_pages = []

        with fitz.open(file_path) as pdf:

            print("PDF pages:", len(pdf))

            for page_number, page in enumerate(pdf, start=1):

                page_text = page.get_text("text").strip()

                # If selectable text is unavailable, use OCR
                if not page_text:

                    print(
                        f"Page {page_number}: "
                        "No selectable text. Starting OCR..."
                    )

                    pix = page.get_pixmap(
                        matrix=fitz.Matrix(2, 2),
                        alpha=False
                    )

                    image = Image.frombytes(
                        "RGB",
                        [pix.width, pix.height],
                        pix.samples
                    )

                    page_text = extract_image_text(image)

                if page_text:
                    extracted_pages.append(page_text)

            extracted_text = "\n\n".join(extracted_pages)

    elif file_extension in [".jpg", ".jpeg", ".png"]:

        with Image.open(file_path) as image:

            print("Image format:", image.format)
            print("Image size:", image.size)
            print("Image mode:", image.mode)

            extracted_text = extract_image_text(image)

    else:

        raise ValueError(
            "Unsupported document format. "
            "Please upload PDF, JPG or PNG."
        )

    extracted_text = extracted_text.strip()

    print("Extracted characters:", len(extracted_text))
    print("Extracted preview:", repr(extracted_text[:500]))
    print("========== END OCR DEBUG ==========\n")

    return extracted_text

@app.route("/")
def home():

    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        dob = request.form.get("dob") or None
        gender = request.form.get("gender", "")
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([
            full_name, email, phone, dob,
            gender, password, confirm_password
        ]):
            flash("Please fill in all required fields.")
            return redirect(url_for("register"))

        try:

            dob_date = date.fromisoformat(dob)

            if dob_date > date.today():
                flash("Date of birth cannot be in the future.")
                return redirect(url_for("register"))

        except ValueError:

            flash("Please enter a valid date of birth.")
            return redirect(url_for("register"))

        allowed_genders = [
            "female",
            "male",
            "other",
            "prefer_not_to_say"
        ]

        if gender not in allowed_genders:
            flash("Please select a valid gender.")
            return redirect(url_for("register"))

        name_pattern = r"^[A-Za-z\s.'-]+$"

        if not re.match(name_pattern, full_name):
            flash("Please enter a valid name.")
            return redirect(url_for("register"))

        email_pattern = r"^[\w.-]+@[\w.-]+\.\w+$"

        if not re.match(email_pattern, email):
            flash("Please enter a valid email address.")
            return redirect(url_for("register"))

        phone_pattern = r"^[0-9]{10,12}$"

        if not re.match(phone_pattern, phone):
            flash("Please enter a valid phone number (10–12 digits).")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        if (
            not re.search(r"[A-Z]", password)
            or not re.search(r"[a-z]", password)
            or not re.search(r"[0-9]", password)
        ):
            flash(
                "Password must contain uppercase, lowercase "
                "and numeric characters."
            )
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)

        connection = None
        cursor = None

        try:

            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO users
                (
                    full_name,
                    email,
                    phone,
                    date_of_birth,
                    gender,
                    password_hash
                )
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                full_name,
                email,
                phone,
                dob,
                gender,
                password_hash
            ))

            connection.commit()

            flash("Account created successfully!")

            return redirect(url_for("login"))

        except mysql.connector.IntegrityError:

            flash("This email is already registered.")

        except mysql.connector.Error as error:

            print("Registration database error:", error)

            flash("Database error. Please try again.")

        except RuntimeError as error:

            print("Registration configuration error:", error)

            flash("Database configuration is missing.")

        finally:

            close_database(cursor, connection)

        return redirect(url_for("register"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        connection = None
        cursor = None

        try:

            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, full_name, password_hash
                FROM users
                WHERE email = %s
            """, (email,))

            user = cursor.fetchone()

            if user and check_password_hash(user[2], password):

                session["user_id"] = user[0]
                session["user_name"] = user[1]

                return redirect(url_for("dashboard"))

            flash("Invalid email or password.")

        except (mysql.connector.Error, RuntimeError) as error:

            print("Login error:", error)

            flash("Unable to log in. Please check database configuration.")

        finally:

            close_database(cursor, connection)

    return render_template("login.html")

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    medical_records_count = 0
    upcoming_appointments_count = 0
    completed_appointments_count = 0

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM medical_records
            WHERE user_id = %s
        """, (session["user_id"],))

        medical_records_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM appointments
            WHERE user_id = %s
            AND appointment_date >= CURDATE()
            AND status = 'Upcoming'
        """, (session["user_id"],))

        upcoming_appointments_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM appointments
            WHERE user_id = %s
            AND status = 'Completed'
        """, (session["user_id"],))

        completed_appointments_count = cursor.fetchone()[0]

    except (mysql.connector.Error, RuntimeError) as error:

        print("Dashboard database error:", error)

        flash("Unable to load some dashboard information.")

    finally:

        close_database(cursor, connection)

    return render_template(
        "dashboard.html",
        user_name=session.get("user_name"),
        medical_records_count=medical_records_count,
        upcoming_appointments_count=upcoming_appointments_count,
        completed_appointments_count=completed_appointments_count
    )

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))

@app.route("/health-profile", methods=["GET", "POST"])
def health_profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        user_id = session["user_id"]

        if request.method == "POST":

            blood_group = request.form.get("blood_group") or None

            allergies = request.form.get(
                "allergies", ""
            ).strip()

            medical_conditions = request.form.get(
                "medical_conditions", ""
            ).strip()

            emergency_name = request.form.get(
                "emergency_contact_name", ""
            ).strip()

            emergency_phone = request.form.get(
                "emergency_contact_phone", ""
            ).strip()

            cursor.execute("""
                INSERT INTO health_profiles
                (
                    user_id,
                    blood_group,
                    allergies,
                    medical_conditions,
                    emergency_contact_name,
                    emergency_contact_phone
                )
                VALUES (%s, %s, %s, %s, %s, %s)

                ON DUPLICATE KEY UPDATE
                    blood_group = VALUES(blood_group),
                    allergies = VALUES(allergies),
                    medical_conditions = VALUES(medical_conditions),
                    emergency_contact_name = VALUES(emergency_contact_name),
                    emergency_contact_phone = VALUES(emergency_contact_phone)
            """, (
                user_id,
                blood_group,
                allergies,
                medical_conditions,
                emergency_name,
                emergency_phone
            ))

            connection.commit()

            flash("Health profile saved successfully!")

        cursor.execute("""
            SELECT
                blood_group,
                allergies,
                medical_conditions,
                emergency_contact_name,
                emergency_contact_phone
            FROM health_profiles
            WHERE user_id = %s
        """, (user_id,))

        profile = cursor.fetchone()

        return render_template(
            "health_profile.html",
            profile=profile
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Health profile database error:", error)

        flash("Unable to save health profile.")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)




@app.route("/medical-passport", methods=["GET", "POST"])
def medical_passport():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        user_id = session["user_id"]

        if request.method == "POST":

            event_title = request.form.get("event_title", "").strip()
            event_type = request.form.get("event_type", "").strip()
            event_date = request.form.get("event_date", "").strip()
            hospital_name = request.form.get("hospital_name", "").strip()
            description = request.form.get("description", "").strip()

            if not event_title or not event_type or not event_date:
                flash("Please complete the required medical event details.")

            else:

                cursor.execute("""
                    INSERT INTO medical_passport
                    (
                        user_id,
                        event_title,
                        event_type,
                        event_date,
                        hospital_name,
                        description
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (
                    user_id,
                    event_title,
                    event_type,
                    event_date,
                    hospital_name or None,
                    description or None
                ))

                connection.commit()

                flash("Medical event added successfully!")

                return redirect(url_for("medical_passport"))

        # Get health profile
        cursor.execute("""
            SELECT
                blood_group,
                allergies,
                medical_conditions,
                emergency_contact_name,
                emergency_contact_phone
            FROM health_profiles
            WHERE user_id = %s
        """, (user_id,))

        profile = cursor.fetchone()

        # Get medical timeline
        cursor.execute("""
            SELECT
                passport_id,
                event_title,
                event_type,
                event_date,
                hospital_name,
                description
            FROM medical_passport
            WHERE user_id = %s
            ORDER BY event_date DESC
        """, (user_id,))

        timeline = cursor.fetchall()

        return render_template(
            "medical_passport.html",
            user_name=session.get("user_name"),
            profile=profile,
            passport=None,
            timeline=timeline
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Medical Passport error:", error)

        flash("Unable to load your medical passport.")
        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)


@app.route("/download-medical-passport")
def download_medical_passport():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        user_id = session["user_id"]

        cursor.execute("""
            SELECT
                blood_group,
                allergies,
                medical_conditions,
                emergency_contact_name,
                emergency_contact_phone
            FROM health_profiles
            WHERE user_id = %s
        """, (user_id,))

        profile = cursor.fetchone()

        # Prepare PDF in memory
        pdf_buffer = BytesIO()

        document = SimpleDocTemplate(
            pdf_buffer,
            pagesize=A4,
            rightMargin=45,
            leftMargin=45,
            topMargin=45,
            bottomMargin=45
        )

        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "PassportTitle",
            parent=styles["Title"],
            fontSize=23,
            textColor=colors.HexColor("#00875B"),
            alignment=TA_CENTER,
            spaceAfter=8
        )

        subtitle_style = ParagraphStyle(
            "PassportSubtitle",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#64748B"),
            alignment=TA_CENTER,
            spaceAfter=25
        )

        heading_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            fontSize=13,
            textColor=colors.HexColor("#00875B"),
            spaceBefore=15,
            spaceAfter=10
        )

        normal_style = ParagraphStyle(
            "FieldText",
            parent=styles["Normal"],
            fontSize=10,
            leading=15,
            wordWrap="CJK"
        )

        story = []

        story.append(Paragraph("MEDIVAULT", title_style))
        story.append(Paragraph(
            "DIGITAL MEDICAL PASSPORT",
            subtitle_style
        ))

        story.append(Paragraph(
            "PERSONAL INFORMATION",
            heading_style
        ))

        user_name = escape(str(session.get("user_name") or "User"))

        story.append(Paragraph(
            f"<b>Passport Holder:</b> {user_name}",
            normal_style
        ))

        story.append(Spacer(1, 18))

        story.append(Paragraph(
            "MEDICAL INFORMATION",
            heading_style
        ))

        fields = [
            ("Blood Group", profile[0] if profile and profile[0] else "Not provided"),
            ("Allergies", profile[1] if profile and profile[1] else "Not provided"),
            ("Medical Conditions", profile[2] if profile and profile[2] else "Not provided"),
            ("Emergency Contact", profile[3] if profile and profile[3] else "Not provided"),
            ("Emergency Phone", profile[4] if profile and profile[4] else "Not provided")
        ]

        table_data = [
            [
                Paragraph("<b>DETAIL</b>", normal_style),
                Paragraph("<b>INFORMATION</b>", normal_style)
            ]
        ]

        for label, value in fields:
            safe_label = escape(str(label))
            safe_value = escape(str(value))

            table_data.append([
                Paragraph(safe_label, normal_style),
                Paragraph(safe_value, normal_style)
            ])

        medical_table = Table(
            table_data,
            colWidths=[145, 325],
            repeatRows=1
        )

        medical_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0),
             colors.HexColor("#D9FFF0")),
            ("TEXTCOLOR", (0, 0), (-1, 0),
             colors.HexColor("#006B49")),
            ("GRID", (0, 0), (-1, -1), 0.5,
             colors.HexColor("#D1DED7")),
            ("BACKGROUND", (0, 1), (-1, -1),
             colors.white),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12)
        ]))

        story.append(medical_table)

        created_date = "Generated on download"

        story.append(Spacer(1, 25))

        story.append(Paragraph(
            f"<b>Passport Created:</b> {created_date}",
            normal_style
        ))

        story.append(Spacer(1, 20))

        story.append(Paragraph(
            "IMPORTANT: This document contains personal medical "
            "information. Keep it secure and update your health "
            "profile whenever your medical information changes.",
            normal_style
        ))

        document.build(story)

        pdf_buffer.seek(0)

        return send_file(
            pdf_buffer,
            mimetype="application/pdf",
            as_attachment=True,
            download_name="MediVault_Medical_Passport.pdf"
        )

    except (mysql.connector.Error, RuntimeError, Exception) as error:

        print("Medical Passport PDF error:", error)

        flash("Unable to generate your medical passport PDF.")
        return redirect(url_for("medical_passport"))

    finally:
        close_database(cursor, connection)



@app.route("/medical-records", methods=["GET", "POST"])
def medical_records():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        user_id = session["user_id"]

        if request.method == "POST":

            document_name = request.form.get(
                "document_name", ""
            ).strip()

            document_type = request.form.get(
                "document_type", ""
            ).strip()

            uploaded_file = request.files.get("file")

            if not document_name or not document_type or not uploaded_file:

                flash("Please complete all fields.")

            elif uploaded_file.filename == "":

                flash("Please select a document.")

            elif not allowed_file(uploaded_file.filename):

                flash("Only PDF, PNG and JPG files are allowed.")

            else:

                original_filename = secure_filename(
                    uploaded_file.filename
                )

                unique_filename = (
                    str(uuid.uuid4()) + "_" + original_filename
                )

                os.makedirs(
                    app.config["UPLOAD_FOLDER"],
                    exist_ok=True
                )

                file_path = os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    unique_filename
                )

                uploaded_file.save(file_path)

                try:

                    cursor.execute("""
                        INSERT INTO medical_records
                        (
                            user_id,
                            document_name,
                            document_type,
                            file_path
                        )
                        VALUES (%s, %s, %s, %s)
                    """, (
                        user_id,
                        document_name,
                        document_type,
                        unique_filename
                    ))

                    connection.commit()

                    flash("Medical document uploaded successfully!")

                except mysql.connector.Error:

                    if os.path.exists(file_path):
                        os.remove(file_path)

                    raise

        cursor.execute("""
            SELECT
                record_id,
                document_name,
                document_type,
                upload_date,
                extracted_text
            FROM medical_records
            WHERE user_id = %s
            ORDER BY upload_date DESC
        """, (user_id,))

        records = cursor.fetchall()

        return render_template(
            "medical_records.html",
            records=records
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Medical records database error:", error)

        flash("Unable to process your document.")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)

@app.route("/download-record/<int:record_id>")
def download_record(record_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT file_path
            FROM medical_records
            WHERE record_id = %s
            AND user_id = %s
        """, (record_id, session["user_id"]))

        record = cursor.fetchone()

        if not record:
            abort(404)

        return send_from_directory(
            app.config["UPLOAD_FOLDER"],
            record[0],
            as_attachment=True
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Download error:", error)

        flash("Unable to download this document.")

        return redirect(url_for("medical_records"))

    finally:

        close_database(cursor, connection)

@app.route("/delete-record/<int:record_id>", methods=["POST"])
def delete_record(record_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT file_path
            FROM medical_records
            WHERE record_id = %s
            AND user_id = %s
        """, (record_id, session["user_id"]))

        record = cursor.fetchone()

        if not record:

            flash("Medical record not found.", "error")

            return redirect(url_for("medical_records"))

        file_path = record[0]

        cursor.execute("""
            DELETE FROM medical_records
            WHERE record_id = %s
            AND user_id = %s
        """, (record_id, session["user_id"]))

        connection.commit()

        if file_path:

            filename = os.path.basename(file_path)

            full_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                filename
            )

            if os.path.isfile(full_path):
                os.remove(full_path)

        flash("Medical record deleted successfully!", "success")

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        print("Delete record database error:", error)

        flash("Unable to delete medical record.", "error")

    except OSError as error:

        print("Delete uploaded file error:", error)

        flash(
            "Database record deleted, but the uploaded file "
            "could not be removed.",
            "warning"
        )

    finally:

        close_database(cursor, connection)

    return redirect(url_for("medical_records"))

@app.route("/extract-text/<int:record_id>")
def extract_record_text(record_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT file_path
            FROM medical_records
            WHERE record_id = %s
            AND user_id = %s
        """, (record_id, session["user_id"]))

        record = cursor.fetchone()

        if not record:
            abort(404)

        file_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            record[0]
        )

        if not os.path.isfile(file_path):

            flash("Medical document file not found.")

            return redirect(url_for("medical_records"))

        # Run PDF or image OCR
        extracted_text = extract_text_from_file(file_path)

        if not extracted_text.strip():

            flash(
                "No readable text was found. "
                "Please check the image quality."
            )

            return redirect(url_for("medical_records"))

        cursor.execute("""
            UPDATE medical_records
            SET extracted_text = %s
            WHERE record_id = %s
            AND user_id = %s
        """, (
            extracted_text,
            record_id,
            session["user_id"]
        ))

        connection.commit()

        flash("Medical report text extracted successfully!")

    except Exception as error:

        print("\nOCR EXTRACTION ERROR:")
        print(type(error).__name__, str(error))

        flash(
            "Unable to extract text. "
            "Check the terminal for the exact error."
        )

    finally:

        close_database(cursor, connection)

    return redirect(url_for("medical_records"))

@app.route("/explain-report/<int:record_id>")
def explain_report(record_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT document_name, extracted_text
            FROM medical_records
            WHERE record_id = %s
            AND user_id = %s
        """, (record_id, session["user_id"]))

        record = cursor.fetchone()

        if not record:
            abort(404)

        if not record[1]:

            flash("Please extract the document text first.")

            return redirect(url_for("medical_records"))

        extracted_text = record[1]

        medical_terms = [
            "haemoglobin",
            "white blood cells",
            "white blood cell count",
            "red blood cells",
            "platelets",
            "blood group",
            "glucose",
            "hematocrit",
            "cholesterol",
            "creatinine",
            "rbc",
            "wbc",
            "hct",
            "hb",
            "hgb",
            "plt",
            "fbs",
            "ldl",
            "tc"
        ]

        explanations = []

        lower_text = extracted_text.lower()

        for term in medical_terms:

            if term in lower_text:

                explanation = explain_medical_term(term)

                if explanation and explanation not in explanations:
                    explanations.append(explanation)

        detected_results = detect_medical_results(
            extracted_text
        )

        detected_ranges = detect_reference_ranges(
            extracted_text
        )

        comparisons = compare_medical_results(
            detected_results,
            detected_ranges
        )

        within_range_count = sum(
            1 for item in comparisons
            if item["status"] == "Within range"
        )

        outside_range_count = sum(
            1 for item in comparisons
            if item["status"] == "Outside range"
        )

        unavailable_count = sum(
            1 for item in comparisons
            if item["status"] == "Reference range not available"
        )

        cursor.execute("""
            DELETE FROM medical_test_results
            WHERE record_id = %s
            AND user_id = %s
        """, (record_id, session["user_id"]))

        for item in comparisons:

            matching_range = next(
                (
                    ref for ref in detected_ranges
                    if ref["test"] == item["test"]
                ),
                None
            )

            reference_min = (
                matching_range["minimum"]
                if matching_range else None
            )

            reference_max = (
                matching_range["maximum"]
                if matching_range else None
            )

            cursor.execute("""
                INSERT INTO medical_test_results
                (
                    user_id,
                    record_id,
                    test_name,
                    result_value,
                    unit,
                    reference_min,
                    reference_max,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                session["user_id"],
                record_id,
                item["test"],
                item["value"],
                item["unit"],
                reference_min,
                reference_max,
                item["status"]
            ))

        connection.commit()

        return render_template(
            "explain_report.html",
            document_name=record[0],
            extracted_text=extracted_text,
            explanations=explanations,
            detected_results=detected_results,
            detected_ranges=detected_ranges,
            comparisons=comparisons,
            within_range_count=within_range_count,
            outside_range_count=outside_range_count,
            unavailable_count=unavailable_count
        )

    except mysql.connector.Error as error:

        if connection and connection.is_connected():
            connection.rollback()

        print("Report explanation error:", error)

        flash("Unable to explain this report.")

        return redirect(url_for("medical_records"))

    finally:

        close_database(cursor, connection)

@app.route("/medical-history")
def medical_history():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                mtr.test_name,
                mtr.result_value,
                mtr.unit,
                mtr.reference_min,
                mtr.reference_max,
                mtr.status,
                mr.document_name,
                mr.upload_date
            FROM medical_test_results AS mtr
            JOIN medical_records AS mr
                ON mtr.record_id = mr.record_id
            WHERE mtr.user_id = %s
            ORDER BY mr.upload_date ASC
        """, (session["user_id"],))

        results = cursor.fetchall()

        chart_data = [
            {
                "test": row[0],
                "value": float(row[1]),
                "date": (
                    row[7].strftime("%Y-%m-%d")
                    if row[7] else ""
                )
            }
            for row in results
            if row[1] is not None
        ]

        test_names = sorted(
            set(row[0] for row in results)
        )

        trend_summary = []

        history_by_test = {}

        for row in results:

            history_by_test.setdefault(
                row[0], []
            ).append(row)

        for test_name, test_rows in history_by_test.items():

            if len(test_rows) >= 2:

                previous = test_rows[-2]
                latest = test_rows[-1]

                previous_value = float(previous[1])
                latest_value = float(latest[1])

                change = latest_value - previous_value

                if change > 0:
                    direction = "Increased"

                elif change < 0:
                    direction = "Decreased"

                else:
                    direction = "No change"

                trend_summary.append({
                    "test": test_name,
                    "previous": previous_value,
                    "latest": latest_value,
                    "change": round(change, 4),
                    "unit": latest[2],
                    "direction": direction,
                    "previous_status": previous[5],
                    "latest_status": latest[5]
                })

            else:

                trend_summary.append({
                    "test": test_name,
                    "direction": "Need at least two reports"
                })

        return render_template(
            "medical_history.html",
            results=results,
            chart_data=chart_data,
            test_names=test_names,
            trend_summary=trend_summary
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Medical history error:", error)

        flash("Unable to load medical history.")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)

@app.route("/appointments")
def appointments():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM appointments
            WHERE user_id = %s
            ORDER BY appointment_date ASC,
                     appointment_time ASC
        """, (session["user_id"],))

        appointment_list = cursor.fetchall()

        return render_template(
            "appointments.html",
            appointments=appointment_list
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Appointments error:", error)

        flash("Unable to load appointments.")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)


@app.route("/add-appointment", methods=["POST"])
def add_appointment():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        doctor_name = request.form.get("doctor_name", "").strip()
        hospital_name = request.form.get("hospital_name", "").strip()
        appointment_date = request.form.get("appointment_date")
        appointment_time = request.form.get("appointment_time")
        reason = request.form.get("reason", "").strip()

        if not all([
            doctor_name,
            hospital_name,
            appointment_date,
            appointment_time
        ]):

            flash("Please complete all required appointment fields.")

            return redirect(url_for("appointments"))

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO appointments
            (
                user_id,
                doctor_name,
                hospital_name,
                appointment_date,
                appointment_time,
                reason
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            session["user_id"],
            doctor_name,
            hospital_name,
            appointment_date,
            appointment_time,
            reason
        ))

        connection.commit()

        flash("Appointment added successfully!")

    except (mysql.connector.Error, RuntimeError) as error:

        print("Appointment error:", error)

        flash("Unable to save appointment.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("appointments"))


@app.route("/edit-appointment/<int:appointment_id>")
def edit_appointment(appointment_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM appointments
            WHERE appointment_id = %s
            AND user_id = %s
        """, (
            appointment_id,
            session["user_id"]
        ))

        appointment = cursor.fetchone()

        if appointment is None:

            flash("Appointment not found.")

            return redirect(url_for("appointments"))

        return render_template(
            "edit_appointment.html",
            appointment=appointment
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Edit appointment error:", error)

        flash("Unable to open appointment.")

        return redirect(url_for("appointments"))

    finally:

        close_database(cursor, connection)


@app.route("/update-appointment/<int:appointment_id>", methods=["POST"])
def update_appointment(appointment_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        doctor_name = request.form.get("doctor_name", "").strip()
        hospital_name = request.form.get("hospital_name", "").strip()
        appointment_date = request.form.get("appointment_date")
        appointment_time = request.form.get("appointment_time")
        reason = request.form.get("reason", "").strip()

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE appointments
            SET doctor_name = %s,
                hospital_name = %s,
                appointment_date = %s,
                appointment_time = %s,
                reason = %s
            WHERE appointment_id = %s
            AND user_id = %s
        """, (
            doctor_name,
            hospital_name,
            appointment_date,
            appointment_time,
            reason,
            appointment_id,
            session["user_id"]
        ))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Appointment updated successfully!")

        else:
            flash("Appointment not found or no changes made.")

    except (mysql.connector.Error, RuntimeError) as error:

        print("Update appointment error:", error)

        flash("Unable to update appointment.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("appointments"))


@app.route("/delete-appointment/<int:appointment_id>", methods=["POST"])
def delete_appointment(appointment_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM appointments
            WHERE appointment_id = %s
            AND user_id = %s
        """, (
            appointment_id,
            session["user_id"]
        ))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Appointment deleted successfully!")

        else:
            flash("Appointment not found.")

    except (mysql.connector.Error, RuntimeError) as error:

        print("Delete appointment error:", error)

        flash("Unable to delete appointment.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("appointments"))


@app.route(
    "/update-appointment-status/<int:appointment_id>",
    methods=["POST"]
)
def update_appointment_status(appointment_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    new_status = request.form.get("status")

    allowed_statuses = [
        "Upcoming",
        "Completed",
        "Cancelled"
    ]

    if new_status not in allowed_statuses:

        flash("Invalid appointment status.")

        return redirect(url_for("appointments"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE appointments
            SET status = %s
            WHERE appointment_id = %s
            AND user_id = %s
        """, (
            new_status,
            appointment_id,
            session["user_id"]
        ))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Appointment status updated successfully!")

        else:
            flash("Appointment not found or no changes made.")

    except (mysql.connector.Error, RuntimeError) as error:

        print("Appointment status error:", error)

        flash("Unable to update appointment status.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("appointments"))

@app.route("/medications")
def medications():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        user_id = session["user_id"]

        cursor.execute("""
            SELECT *
            FROM medications
            WHERE user_id = %s
            ORDER BY created_at DESC
        """, (user_id,))

        medication_list = cursor.fetchall()

        cursor.execute("""
            SELECT
                ml.log_id,
                ml.medication_id,
                ml.taken_at,
                m.medicine_name,
                m.dosage
            FROM medication_logs ml
            JOIN medications m
                ON ml.medication_id = m.medication_id
            WHERE ml.user_id = %s
            ORDER BY ml.taken_at DESC
        """, (user_id,))

        medication_history = cursor.fetchall()

        cursor.execute("""
            SELECT
                COUNT(*) AS total_medications,

                COALESCE(
                    SUM(
                        CASE WHEN EXISTS (
                            SELECT 1
                            FROM medication_logs ml
                            WHERE ml.medication_id = m.medication_id
                            AND ml.user_id = m.user_id
                            AND DATE(ml.taken_at) = CURDATE()
                        )
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS taken_today,

                COALESCE(
                    SUM(
                        CASE WHEN NOT EXISTS (
                            SELECT 1
                            FROM medication_logs ml
                            WHERE ml.medication_id = m.medication_id
                            AND ml.user_id = m.user_id
                            AND DATE(ml.taken_at) = CURDATE()
                        )
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS pending_today

            FROM medications m
            WHERE m.user_id = %s
            AND m.start_date <= CURDATE()
            AND (
                m.end_date IS NULL
                OR m.end_date >= CURDATE()
            )
        """, (user_id,))

        daily_summary = cursor.fetchone()

        return render_template(
            "medications.html",
            medications=medication_list,
            medication_history=medication_history,
            daily_summary=daily_summary
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Medication page error:", error)

        flash("Unable to load medications.")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)


@app.route("/add-medication", methods=["POST"])
def add_medication():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        medicine_name = request.form.get("medicine_name", "").strip()
        dosage = request.form.get("dosage", "").strip()
        frequency = request.form.get("frequency", "").strip()
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date") or None
        instructions = request.form.get("instructions", "").strip()
        reminder_time = request.form.get("reminder_time") or None

        reminder_enabled = (
            request.form.get("reminder_enabled") == "on"
        )

        if not all([
            medicine_name,
            dosage,
            frequency,
            start_date
        ]):

            flash("Please complete all required medication fields.")

            return redirect(url_for("medications"))

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO medications
            (
                user_id,
                medicine_name,
                dosage,
                frequency,
                start_date,
                end_date,
                instructions,
                reminder_time,
                reminder_enabled
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            session["user_id"],
            medicine_name,
            dosage,
            frequency,
            start_date,
            end_date,
            instructions,
            reminder_time,
            reminder_enabled
        ))

        connection.commit()

        flash("Medication added successfully!")

    except (mysql.connector.Error, RuntimeError) as error:

        print("Add medication error:", error)

        flash("Unable to add medication.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("medications"))


@app.route("/edit-medication/<int:medication_id>", methods=["GET", "POST"])
def edit_medication(medication_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":

            medicine_name = request.form.get("medicine_name", "").strip()
            dosage = request.form.get("dosage", "").strip()
            frequency = request.form.get("frequency", "").strip()
            start_date = request.form.get("start_date")
            end_date = request.form.get("end_date") or None
            instructions = request.form.get("instructions", "").strip()
            reminder_time = request.form.get("reminder_time") or None

            reminder_enabled = (
                request.form.get("reminder_enabled") == "on"
            )

            cursor.execute("""
                UPDATE medications
                SET medicine_name = %s,
                    dosage = %s,
                    frequency = %s,
                    start_date = %s,
                    end_date = %s,
                    instructions = %s,
                    reminder_time = %s,
                    reminder_enabled = %s
                WHERE medication_id = %s
                AND user_id = %s
            """, (
                medicine_name,
                dosage,
                frequency,
                start_date,
                end_date,
                instructions,
                reminder_time,
                reminder_enabled,
                medication_id,
                session["user_id"]
            ))

            connection.commit()

            if cursor.rowcount > 0:
                flash("Medication updated successfully!")

            else:
                flash("Medication not found or no changes made.")

            return redirect(url_for("medications"))

        cursor.execute("""
            SELECT *
            FROM medications
            WHERE medication_id = %s
            AND user_id = %s
        """, (
            medication_id,
            session["user_id"]
        ))

        medicine = cursor.fetchone()

        if not medicine:

            flash("Medication not found.")

            return redirect(url_for("medications"))

        return render_template(
            "edit_medication.html",
            medicine=medicine
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Edit medication error:", error)

        flash("Unable to edit medication.")

        return redirect(url_for("medications"))

    finally:

        close_database(cursor, connection)


@app.route("/delete-medication/<int:medication_id>", methods=["POST"])
def delete_medication(medication_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM medications
            WHERE medication_id = %s
            AND user_id = %s
        """, (
            medication_id,
            session["user_id"]
        ))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Medication deleted successfully!")

        else:
            flash("Medication not found.")

    except (mysql.connector.Error, RuntimeError) as error:

        print("Delete medication error:", error)

        flash("Unable to delete medication.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("medications"))

@app.route(
    "/mark-medication-taken/<int:medication_id>",
    methods=["POST"]
)
def mark_medication_taken(medication_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        user_id = session["user_id"]

        cursor.execute("""
            SELECT medication_id
            FROM medications
            WHERE medication_id = %s
            AND user_id = %s
        """, (
            medication_id,
            user_id
        ))

        medication = cursor.fetchone()

        if not medication:

            flash("Medication not found.")

            return redirect(url_for("medications"))

        cursor.execute("""
            SELECT log_id
            FROM medication_logs
            WHERE medication_id = %s
            AND user_id = %s
            AND taken_at >= DATE_SUB(NOW(), INTERVAL 5 MINUTE)
        """, (
            medication_id,
            user_id
        ))

        existing_log = cursor.fetchone()

        if existing_log:

            flash(
                "This medication was already marked as taken recently."
            )

        else:

            cursor.execute("""
                INSERT INTO medication_logs
                (medication_id, user_id)
                VALUES (%s, %s)
            """, (
                medication_id,
                user_id
            ))

            connection.commit()

            flash("Medication marked as taken successfully!")

    except (mysql.connector.Error, RuntimeError) as error:

        if connection and connection.is_connected():
            connection.rollback()

        print("Medication tracking error:", error)

        flash("Unable to update medication history.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("medications"))


# =========================================================
# EMERGENCY PROFILE
# =========================================================

@app.route("/emergency-profile", methods=["GET", "POST"])
def emergency_profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        user_id = session["user_id"]

        cursor.execute("""
            SELECT access_token
            FROM emergency_profiles
            WHERE user_id = %s
        """, (user_id,))

        emergency = cursor.fetchone()

        if not emergency:

            access_token = secrets.token_urlsafe(32)

            cursor.execute("""
                INSERT INTO emergency_profiles
                (user_id, access_token)
                VALUES (%s, %s)
            """, (
                user_id,
                access_token
            ))

            connection.commit()

        if request.method == "POST":

            try:

                expiry_days = int(
                    request.form.get("expiry_days", 30)
                )

            except (ValueError, TypeError):

                expiry_days = 30

            if expiry_days not in [1, 7, 30]:
                expiry_days = 30

            share_blood_group = (
                1 if request.form.get("share_blood_group") else 0
            )

            share_allergies = (
                1 if request.form.get("share_allergies") else 0
            )

            share_conditions = (
                1 if request.form.get("share_conditions") else 0
            )

            share_emergency_contact = (
                1 if request.form.get("share_emergency_contact") else 0
            )

            cursor.execute("""
                UPDATE emergency_profiles
                SET share_blood_group = %s,
                    share_allergies = %s,
                    share_conditions = %s,
                    share_emergency_contact = %s,
                    expiry_days = %s,
                    expires_at = DATE_ADD(
                        CURRENT_TIMESTAMP,
                        INTERVAL %s DAY
                    )
                WHERE user_id = %s
            """, (
                share_blood_group,
                share_allergies,
                share_conditions,
                share_emergency_contact,
                expiry_days,
                expiry_days,
                user_id
            ))

            connection.commit()

            flash("Emergency sharing preferences saved!")

        cursor.execute("""
            SELECT
                access_token,
                share_blood_group,
                share_allergies,
                share_conditions,
                share_emergency_contact,
                last_regenerated_at,
                expiry_days,
                expires_at,
                (
                    expires_at IS NOT NULL
                    AND expires_at <= CURRENT_TIMESTAMP
                ) AS is_expired
            FROM emergency_profiles
            WHERE user_id = %s
        """, (user_id,))

        emergency = cursor.fetchone()

        return render_template(
            "emergency_profile.html",
            emergency=emergency
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Emergency profile database error:", error)

        flash("Emergency profile error: " + str(error))

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)

@app.route("/regenerate-emergency-qr", methods=["POST"])
def regenerate_emergency_qr():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        new_token = secrets.token_urlsafe(32)

        cursor.execute("""
            UPDATE emergency_profiles
            SET access_token = %s,
                last_regenerated_at = CURRENT_TIMESTAMP,
                expires_at = DATE_ADD(
                    CURRENT_TIMESTAMP,
                    INTERVAL expiry_days DAY
                )
            WHERE user_id = %s
        """, (
            new_token,
            session["user_id"]
        ))

        if cursor.rowcount == 0:

            flash("Emergency profile not found.")

            return redirect(url_for("emergency_profile"))

        connection.commit()

        flash(
            "Old QR code revoked! Generate your new QR code."
        )

    except (mysql.connector.Error, RuntimeError) as error:

        if connection and connection.is_connected():
            connection.rollback()

        print("QR revocation error:", error)

        flash("Unable to regenerate QR code.")

    finally:

        close_database(cursor, connection)

    return redirect(url_for("emergency_profile"))

@app.route("/generate-emergency-qr")
def generate_emergency_qr():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT access_token, expires_at
            FROM emergency_profiles
            WHERE user_id = %s
        """, (session["user_id"],))

        emergency = cursor.fetchone()

        if not emergency:

            flash("Please create your emergency profile first.")

            return redirect(url_for("emergency_profile"))

        access_token = emergency[0]
        expires_at = emergency[1]

        if expires_at and expires_at <= datetime.now():

            flash("Your QR code has expired. Please regenerate it.")

            return redirect(url_for("emergency_profile"))

        public_url = url_for(
            "emergency_public_profile",
            token=access_token,
            _external=True
        )

        qr_folder = os.path.join(
            app.root_path,
            "static",
            "qr_codes"
        )

        os.makedirs(qr_folder, exist_ok=True)

        qr = qrcode.make(public_url)

        qr_filename = (
            f"emergency_{session['user_id']}.png"
        )

        qr.save(
            os.path.join(qr_folder, qr_filename)
        )

        return render_template(
            "emergency_qr.html",
            qr_filename=qr_filename,
            public_url=public_url
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("QR generation error:", error)

        flash("Unable to generate emergency QR code.")

        return redirect(url_for("emergency_profile"))

    finally:

        close_database(cursor, connection)

@app.route("/emergency-view/<token>")
def emergency_public_profile(token):

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                u.full_name,
                hp.blood_group,
                hp.allergies,
                hp.medical_conditions,
                hp.emergency_contact_name,
                hp.emergency_contact_phone,
                ep.share_blood_group,
                ep.share_allergies,
                ep.share_conditions,
                ep.share_emergency_contact,
                ep.expires_at,
                (
                    ep.expires_at IS NOT NULL
                    AND ep.expires_at <= CURRENT_TIMESTAMP
                ) AS is_expired
            FROM emergency_profiles ep
            JOIN users u
                ON ep.user_id = u.user_id
            LEFT JOIN health_profiles hp
                ON ep.user_id = hp.user_id
            WHERE ep.access_token = %s
        """, (token,))

        record = cursor.fetchone()

        if not record:
            abort(404)

        if record[11]:
            abort(410)

        emergency_data = {

            "full_name": record[0],

            "blood_group": (
                record[1] if record[6] else None
            ),

            "allergies": (
                record[2] if record[7] else None
            ),

            "medical_conditions": (
                record[3] if record[8] else None
            ),

            "emergency_contact_name": (
                record[4] if record[9] else None
            ),

            "emergency_contact_phone": (
                record[5] if record[9] else None
            )
        }

        return render_template(
            "emergency_public.html",
            emergency=emergency_data
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Public emergency profile error:", error)

        abort(500)

    finally:

        close_database(cursor, connection)

@app.route("/test-db")
def test_db():

    connection = None

    try:

        connection = get_db_connection()

        return "MediVault database connected successfully!"

    except Exception as error:

        print("Database connection error:", error)

        return "Database connection failed. Check your database settings."

    finally:

        if connection and connection.is_connected():
            connection.close()

@app.route("/test-ocr")
def test_ocr():

    try:

        image_path = os.path.join(
            app.root_path,
            "sample_report.png"
        )

        if not os.path.isfile(image_path):
            return "OCR test image not found: sample_report.png"

        with Image.open(image_path) as image:

            extracted_text = extract_image_text(image)

        return (
            "<h2>Medical Report Text Extracted</h2>"
            f"<pre>{extracted_text}</pre>"
        )

    except Exception as error:

        print("OCR test error:", error)

        return f"OCR Error: {error}"

@app.route("/ai-report")
def ai_report():
    return redirect(url_for("ai_chat"))

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT record_id, document_name, upload_date, extracted_text
            FROM medical_records
            WHERE user_id = %s
            ORDER BY upload_date DESC
        """, (session["user_id"],))

        records = cursor.fetchall()

        return render_template(
            "ai_report.html",
            records=records
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("AI Report database error:", error)

        flash("Unable to load your medical reports.", "error")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)

@app.route("/health-analytics")
def health_analytics():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                mtr.test_name,
                mtr.result_value,
                mtr.unit,
                mtr.reference_min,
                mtr.reference_max,
                mtr.status,
                mr.document_name,
                mr.upload_date
            FROM medical_test_results AS mtr
            JOIN medical_records AS mr
                ON mtr.record_id = mr.record_id
            WHERE mtr.user_id = %s
            ORDER BY mr.upload_date ASC
        """, (session["user_id"],))

        results = cursor.fetchall()

        chart_data = []
        test_history = {}

        for row in results:

            test_name = row[0]
            result_value = row[1]
            unit = row[2]
            status = row[5]
            upload_date = row[7]

            if result_value is None:
                continue

            try:
                numeric_value = float(result_value)

            except (TypeError, ValueError):
                continue

            if upload_date:
                date_label = upload_date.strftime("%Y-%m-%d")

            else:
                date_label = "Unknown"

            chart_data.append({
                "test": test_name,
                "value": numeric_value,
                "date": date_label
            })

            if test_name not in test_history:
                test_history[test_name] = []

            test_history[test_name].append({
                "value": numeric_value,
                "unit": unit,
                "date": date_label,
                "status": status
            })

        test_names = sorted(test_history.keys())

        trend_summary = []

        for test_name, entries in test_history.items():

            if len(entries) >= 2:

                previous = entries[-2]
                latest = entries[-1]

                change = latest["value"] - previous["value"]

                if change > 0:
                    direction = "Increased"

                elif change < 0:
                    direction = "Decreased"

                else:
                    direction = "No change"

            else:

                previous = None
                latest = entries[-1]
                change = None
                direction = "Need at least two reports"

            trend_summary.append({
                "test": test_name,
                "previous": previous["value"] if previous else None,
                "latest": latest["value"],
                "change": change,
                "unit": latest["unit"],
                "direction": direction,
                "status": latest["status"]
            })

        return render_template(
            "health_analytics.html",
            results=results,
            chart_data=chart_data,
            test_names=test_names,
            trend_summary=trend_summary
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Health Analytics database error:", error)

        flash("Unable to load your health analytics.", "error")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)

@app.route("/compare-reports", methods=["GET", "POST"])
def compare_reports():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        user_id = session["user_id"]

        # Get this user's uploaded medical reports
        cursor.execute("""
            SELECT record_id, document_name, upload_date
            FROM medical_records
            WHERE user_id = %s
            ORDER BY upload_date DESC
        """, (user_id,))

        records = cursor.fetchall()

        comparisons = []
        selected_records = None

        if request.method == "POST":

            try:

                previous_id = int(
                    request.form.get("previous_record")
                )

                latest_id = int(
                    request.form.get("latest_record")
                )

            except (ValueError, TypeError):

                flash("Please select two valid medical reports.")

                return render_template(
                    "compare_reports.html",
                    records=records,
                    comparisons=comparisons,
                    selected_records=selected_records
                )

            if previous_id == latest_id:

                flash("Please select two different reports.")

            else:

                cursor.execute("""
                    SELECT record_id, document_name
                    FROM medical_records
                    WHERE user_id = %s
                    AND record_id IN (%s, %s)
                """, (
                    user_id,
                    previous_id,
                    latest_id
                ))

                selected_records = cursor.fetchall()

                if len(selected_records) != 2:

                    flash(
                        "One or both selected reports "
                        "could not be found."
                    )

                    selected_records = None

                else:

                    cursor.execute("""
                        SELECT
                            record_id,
                            test_name,
                            result_value,
                            unit,
                            status
                        FROM medical_test_results
                        WHERE user_id = %s
                        AND record_id IN (%s, %s)
                    """, (
                        user_id,
                        previous_id,
                        latest_id
                    ))

                    results = cursor.fetchall()

                    previous_results = {
                        row["test_name"]: row
                        for row in results
                        if row["record_id"] == previous_id
                    }

                    latest_results = {
                        row["test_name"]: row
                        for row in results
                        if row["record_id"] == latest_id
                    }

                    all_tests = sorted(
                        set(previous_results.keys())
                        | set(latest_results.keys())
                    )

                    for test_name in all_tests:

                        previous = previous_results.get(test_name)
                        latest = latest_results.get(test_name)

                        previous_value = (
                            float(previous["result_value"])
                            if previous and previous["result_value"] is not None
                            else None
                        )

                        latest_value = (
                            float(latest["result_value"])
                            if latest and latest["result_value"] is not None
                            else None
                        )

                        if previous_value is None:

                            change = None
                            direction = "New result"

                        elif latest_value is None:

                            change = None
                            direction = "Not in latest report"

                        else:

                            change = latest_value - previous_value

                            if change > 0:
                                direction = "Increased"

                            elif change < 0:
                                direction = "Decreased"

                            else:
                                direction = "No change"

                        comparisons.append({
                            "test": test_name,
                            "previous": previous_value,
                            "latest": latest_value,
                            "unit": (
                                latest["unit"] if latest
                                else previous["unit"]
                            ),
                            "change": change,
                            "direction": direction,
                            "previous_status": (
                                previous["status"] if previous
                                else "Not available"
                            ),
                            "latest_status": (
                                latest["status"] if latest
                                else "Not available"
                            )
                        })

                    if not comparisons:

                        flash(
                            "No processed medical test results were found "
                            "for the selected reports."
                        )

        return render_template(
            "compare_reports.html",
            records=records,
            comparisons=comparisons,
            selected_records=selected_records
        )

    except (mysql.connector.Error, RuntimeError) as error:

        print("Report comparison database error:", error)

        flash("Unable to compare medical reports.")

        return redirect(url_for("dashboard"))

    finally:

        close_database(cursor, connection)



@app.route("/ai-chat", methods=["GET", "POST"])
def ai_chat():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    if "ai_chat_conversation_id" not in session:
        session["ai_chat_conversation_id"] = secrets.token_urlsafe(16)

    conversation_id = session["ai_chat_conversation_id"]

    connection = None
    cursor = None
    records = []
    chat_history = []

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Load the user's uploaded medical reports
        cursor.execute("""
            SELECT record_id, document_name
            FROM medical_records
            WHERE user_id = %s
            ORDER BY upload_date DESC
        """, (user_id,))

        records = cursor.fetchall()

        # Process a new question
        if request.method == "POST":

            question = request.form.get("question", "").strip()
            record_id = request.form.get("record_id", "").strip()

            if question:

                extracted_text = None

                # Retrieve the selected report securely
                if record_id:

                    cursor.execute("""
                        SELECT extracted_text
                        FROM medical_records
                        WHERE record_id = %s AND user_id = %s
                    """, (record_id, user_id))

                    report = cursor.fetchone()

                    if report:
                        extracted_text = report[0]

                # Load previous conversation BEFORE answering
                cursor.execute("""
                    SELECT role, message, created_at
                    FROM ai_chat_messages
                    WHERE user_id = %s AND conversation_id = %s
                    ORDER BY message_id ASC
                """, (user_id, conversation_id))

                chat_history = cursor.fetchall()

                # Generate assistant response
                response = generate_ai_response(
                    question,
                    extracted_text,
                    chat_history
                )

                # Save the user's question
                cursor.execute("""
                    INSERT INTO ai_chat_messages
                    (user_id, conversation_id, role, message)
                    VALUES (%s, %s, %s, %s)
                """, (
                    user_id,
                    conversation_id,
                    "user",
                    question
                ))

                # Save the assistant's response
                cursor.execute("""
                    INSERT INTO ai_chat_messages
                    (user_id, conversation_id, role, message)
                    VALUES (%s, %s, %s, %s)
                """, (
                    user_id,
                    conversation_id,
                    "assistant",
                    response
                ))

                connection.commit()

        # Retrieve complete conversation history
        cursor.execute("""
            SELECT role, message, created_at
            FROM ai_chat_messages
            WHERE user_id = %s AND conversation_id = %s
            ORDER BY message_id ASC
        """, (user_id, conversation_id))

        chat_history = cursor.fetchall()

    except (mysql.connector.Error, RuntimeError) as error:

        print("AI Chat database error:", error)

        if connection:
            connection.rollback()

        flash(
            "Unable to load or save your chat. Please try again.",
            "error"
        )

        records = []
        chat_history = []

    finally:
        close_database(cursor, connection)

    return render_template(
        "ai_chat.html",
        records=records,
        chat_history=chat_history
    )



if __name__ == "__main__":

    app.run(host="0.0.0.0", port=5000, debug=True)