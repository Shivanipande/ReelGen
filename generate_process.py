# This file looks for new folders inside user uploads and converts them to reel if they are not already converted
import os 
from text_to_audio import text_to_speech_file
import time
import subprocess
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def text_to_audio(folder):
    """Generate audio from text description"""
    logger.info(f"TTA - {folder}")
    desc_path = os.path.join("user_uploads", folder, "desc.txt")
    try:
        with open(desc_path, "r", encoding="utf-8") as f:
            text = f.read().strip()
        if text:
            logger.info(f"Processing text for {folder}: {text[:50]}...")
            try:
                # text_to_speech_file(text, folder)
                logger.info(f"Successfully generated audio for {folder}")
                return True
            except Exception as e:
                logger.error(f"Failed to generate audio for {folder}: {e}")
                return False
        else:
            logger.warning(f"Empty description for {folder}")
            return False
    except FileNotFoundError:
        logger.error(f"desc.txt not found for {folder}")
        return False
    except Exception as e:
        logger.error(f"Error reading desc.txt for {folder}: {e}")
        return False

def validate_audio_file(audio_path):
    """Validate that the audio file exists and is a valid MP3 file"""
    if not os.path.exists(audio_path):
        logger.error(f"Audio file does not exist: {audio_path}")
        return False
    
    file_size = os.path.getsize(audio_path)
    if file_size == 0:
        logger.error(f"Audio file is empty (0 bytes): {audio_path}")
        return False
    
    if file_size < 100:  # MP3 files should be at least a few hundred bytes
        logger.warning(f"Audio file is very small ({file_size} bytes): {audio_path}")
    
    # Try to validate with ffprobe
    try:
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=format_name',
             '-of', 'default=noprint_wrappers=1:nokey=1', audio_path],
            capture_output=True, text=True, check=True, timeout=5
        )
        format_name = result.stdout.strip().lower()
        if 'mp3' not in format_name and 'mpeg' not in format_name:
            logger.warning(f"Audio file format may not be MP3: {format_name}")
        logger.info(f"Audio file validated: {audio_path} ({file_size} bytes, format: {format_name})")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Audio file validation failed for {audio_path}: {e.stderr}")
        return False
    except Exception as e:
        logger.warning(f"Could not validate audio file format for {audio_path}: {e}")
        # Still return True if file exists and has content, let FFmpeg handle it
        return True

def get_audio_duration(audio_path):
    """Get audio duration in seconds using ffprobe"""
    try:
        # Use ffprobe directly without shell=True for security
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
             '-of', 'default=noprint_wrappers=1:nokey=1', audio_path],
            capture_output=True, text=True, check=True, timeout=10
        )
        duration = float(result.stdout.strip())
        return duration
    except (subprocess.CalledProcessError, ValueError, subprocess.TimeoutExpired) as e:
        logger.warning(f"Could not get audio duration for {audio_path}: {e}. Using default 1 second per image.")
        return None

def create_reel(folder):
    """Create a video reel from images and audio"""
    folder_path = os.path.join("user_uploads", folder)
    audio_path = os.path.join(folder_path, "audio.mp3")
    
    # Check if audio file exists and is valid
    if not os.path.exists(audio_path):
        logger.error(f"audio.mp3 not found in {folder_path}. Skipping reel creation.")
        return False
    
    # Validate the audio file before proceeding
    if not validate_audio_file(audio_path):
        logger.error(f"Invalid audio file at {audio_path}. Skipping reel creation.")
        return False
    
    # Find all image files using pathlib for better performance
    image_extensions = {'.png', '.jpg', '.jpeg', '.avif', '.webp'}
    folder_obj = Path(folder_path)
    image_files = [
        f.name for f in folder_obj.iterdir()
        if f.is_file() and f.suffix.lower() in image_extensions
        and f.name not in {'desc.txt', 'audio.mp3', 'input.txt'}
    ]
    
    # Check if we have any images
    if not image_files:
        logger.error(f"No image files found in {folder_path}. Skipping reel creation.")
        return False
    
    # Sort image files to ensure consistent order
    image_files.sort()
    logger.info(f"Found {len(image_files)} images in {folder}")
    
    # Get audio duration and calculate duration per image
    audio_duration = get_audio_duration(audio_path)
    if audio_duration:
        duration_per_image = audio_duration / len(image_files)
        logger.info(f"Audio duration: {audio_duration:.2f}s, {len(image_files)} images, {duration_per_image:.2f}s per image")
    else:
        duration_per_image = 1.0  # Default fallback
        logger.warning(f"Using default duration of 1.0s per image for {folder}")
    
    # Regenerate input.txt with actual filenames and calculated durations
    input_txt_path = os.path.join(folder_path, "input.txt")
    abs_folder_path = os.path.abspath(folder_path)
    
    # Build input.txt content in memory (more efficient)
    input_content = []
    for img_file in image_files:
        abs_img_path = os.path.join(abs_folder_path, img_file).replace('\\', '/')
        input_content.append(f"file '{abs_img_path}'\nduration {duration_per_image:.3f}\n")
    
    # Write input.txt once
    with open(input_txt_path, "w", encoding="utf-8") as f:
        f.writelines(input_content)
    
    logger.debug(f"Generated input.txt with {len(image_files)} images, {duration_per_image:.3f}s each")
    
    # Ensure output directory exists
    os.makedirs("static/reels", exist_ok=True)
    
    # Use absolute paths for all files
    abs_input_txt = os.path.abspath(input_txt_path).replace('\\', '/')
    abs_audio = os.path.abspath(audio_path).replace('\\', '/')
    abs_output = os.path.abspath(f"static/reels/{folder}.mp4").replace('\\', '/')
    
    # FFmpeg command without shell=True for security
    ffmpeg_cmd = [
        'ffmpeg', '-f', 'concat', '-safe', '0',
        '-i', abs_input_txt,
        '-i', abs_audio,
        '-vf', 'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black',
        '-c:v', 'libx264',
        '-c:a', 'aac',
        '-shortest',
        '-r', '30',
        '-pix_fmt', 'yuv420p',
        '-y',  # Overwrite output file if exists
        abs_output
    ]
    
    try:
        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            check=True,
            timeout=300  # 5 minute timeout
        )
        logger.info(f"Successfully created reel: {folder}")
        return True
    except subprocess.TimeoutExpired:
        logger.error(f"FFmpeg timeout for {folder}")
        return False
    except subprocess.CalledProcessError as e:
        logger.error(f"Error creating reel for {folder}: {e.stderr}")
        return False

def load_done_folders(done_file="done.txt"):
    """Load list of processed folders from file"""
    if os.path.exists(done_file):
        try:
            with open(done_file, "r", encoding="utf-8") as f:
                return {line.strip() for line in f if line.strip()}
        except Exception as e:
            logger.error(f"Error reading {done_file}: {e}")
    return set()


def save_done_folder(folder, done_file="done.txt"):
    """Append folder to done list"""
    try:
        with open(done_file, "a", encoding="utf-8") as f:
            f.write(f"{folder}\n")
    except Exception as e:
        logger.error(f"Error writing to {done_file}: {e}")


if __name__ == "__main__":
    # Create done.txt if it doesn't exist
    done_file = "done.txt"
    if not os.path.exists(done_file):
        Path(done_file).touch()
    
    logger.info("Starting reel generation process...")
    
    while True:
        try:
            logger.debug("Processing queue...")
            done_folders = load_done_folders(done_file)
            
            # Get all folders in user_uploads
            uploads_dir = Path("user_uploads")
            if not uploads_dir.exists():
                logger.warning("user_uploads directory does not exist")
                time.sleep(10)
                continue
            
            folders = [d.name for d in uploads_dir.iterdir() if d.is_dir() and not d.name.startswith('.')]
            
            for folder in folders:
                if folder not in done_folders:
                    folder_path = uploads_dir / folder
                    try:
                        logger.info(f"Processing folder: {folder}")
                        # Generate the audio.mp3 from desc.txt
                        if text_to_audio(folder):
                            # Convert the images and audio.mp3 inside the folder to a reel
                            if create_reel(folder):
                                save_done_folder(folder, done_file)
                                done_folders.add(folder)  # Update cache
                                logger.info(f"Successfully processed and marked {folder} as done")
                            else:
                                logger.error(f"Failed to create reel for {folder}")
                        else:
                            logger.error(f"Failed to generate audio for {folder}")
                    except Exception as e:
                        logger.error(f"Error processing folder {folder}: {e}", exc_info=True)
                        # Don't mark as done if there was an error
            
            # Sleep longer if no new folders to process
            if not any(f not in done_folders for f in folders):
                time.sleep(10)  # Check less frequently when idle
            else:
                time.sleep(4)  # Check more frequently when processing
                
        except KeyboardInterrupt:
            logger.info("Process interrupted by user")
            break
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {e}", exc_info=True)
            time.sleep(10)