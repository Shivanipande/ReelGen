from flask import Flask, render_template, request, flash, redirect, url_for
import uuid
from werkzeug.utils import secure_filename
import os
import logging

UPLOAD_FOLDER = 'user_uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'avif', 'webp'}

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/create", methods=["GET", "POST"])
def create():
    myid = uuid.uuid1()
    if request.method == "POST":
        rec_id = request.form.get("uuid")
        desc = request.form.get("text", "").strip()
        
        if not rec_id:
            flash("Invalid request ID", "error")
            return redirect(url_for("create"))
        
        # Create upload directory once
        upload_dir = os.path.join(app.config['UPLOAD_FOLDER'], rec_id)
        os.makedirs(upload_dir, exist_ok=True)
        
        # Save description once
        desc_path = os.path.join(upload_dir, "desc.txt")
        with open(desc_path, "w", encoding="utf-8") as f:
            f.write(desc)
        
        # Process all files and build input.txt content in memory
        input_files = []
        input_txt_lines = []
        
        for key, file in request.files.items():
            if file and file.filename:
                filename = secure_filename(file.filename)
                if allowed_file(filename):
                    file_path = os.path.join(upload_dir, filename)
                    file.save(file_path)
                    input_files.append(filename)
                    input_txt_lines.append(f"file '{filename}'\nduration 1\n")
                    logger.info(f"Saved file: {filename} for {rec_id}")
        
        # Write input.txt once with all entries
        if input_txt_lines:
            input_txt_path = os.path.join(upload_dir, "input.txt")
            with open(input_txt_path, "w", encoding="utf-8") as f:
                f.writelines(input_txt_lines)
            logger.info(f"Created input.txt with {len(input_files)} files for {rec_id}")
        else:
            logger.warning(f"No valid files uploaded for {rec_id}")

    return render_template("create.html", myid=myid)


@app.route("/gallery")
def gallery():
    try:
        reels_dir = "static/reels"
        if os.path.exists(reels_dir):
            reels = [f for f in os.listdir(reels_dir) 
                    if f.endswith('.mp4') and os.path.isfile(os.path.join(reels_dir, f))]
            reels.sort(reverse=True)  # Newest first
        else:
            reels = []
        return render_template("gallery.html", reels=reels)
    except Exception as e:
        logger.error(f"Error loading gallery: {e}")
        return render_template("gallery.html", reels=[])

if __name__ == "__main__":
    app.run(debug=True)