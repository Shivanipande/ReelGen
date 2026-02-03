
import os
import uuid
import logging
from elevenlabs import VoiceSettings
from elevenlabs.client import ElevenLabs
from config import ELEVENLABS_API_KEY

logger = logging.getLogger(__name__)

 
client = ElevenLabs(
    api_key=ELEVENLABS_API_KEY
)


def text_to_speech_file(text: str, folder: str) -> str:
    """
    Generate audio from text using ElevenLabs API and save to file.
    Returns the path to the saved audio file, or raises an exception on error.
    """
    # Generating a unique file name for the output MP3 file
    save_file_path = os.path.join("user_uploads", folder, "audio.mp3")
    
    # Ensure directory exists
    os.makedirs(os.path.dirname(save_file_path), exist_ok=True)

    try:
        # Calling the text_to_speech conversion API with detailed parameters
        logger.info(f"Calling ElevenLabs API for folder {folder} with text length: {len(text)}")
        response = client.text_to_speech.convert(
            voice_id="pNInz6obpgDQGcFmaJgB", # Adam pre-made voice
            output_format="mp3_22050_32",
            text=text,
            model_id="eleven_turbo_v2_5", # use the turbo model for low latency
            # Optional voice settings that allow you to customize the output
            voice_settings=VoiceSettings(
                stability=0.0,
                similarity_boost=1.0,
                style=0.0,
                use_speaker_boost=True,
                speed=1.0,
            ),
        )

        # Writing the audio to a file
        bytes_written = 0
        with open(save_file_path, "wb") as f:
            for chunk in response:
                if chunk:
                    f.write(chunk)
                    bytes_written += len(chunk)

        # Validate that the file was created and has content
        if not os.path.exists(save_file_path):
            raise Exception(f"Audio file was not created at {save_file_path}")
        
        file_size = os.path.getsize(save_file_path)
        if file_size == 0:
            raise Exception(f"Audio file is empty (0 bytes) at {save_file_path}")
        
        if bytes_written == 0:
            raise Exception(f"No data was written to audio file at {save_file_path}")
        
        if file_size < 100:  # MP3 files should be at least a few hundred bytes
            logger.warning(f"Audio file is very small ({file_size} bytes) - may be corrupted")

        logger.info(f"Successfully saved audio file: {save_file_path} ({file_size} bytes, {bytes_written} bytes written)")
        print(f"{save_file_path}: A new audio file was saved successfully! ({file_size} bytes)")

        # Return the path of the saved audio file
        return save_file_path
    
    except Exception as e:
        # Clean up corrupted file if it exists
        if os.path.exists(save_file_path):
            try:
                os.remove(save_file_path)
                logger.warning(f"Removed corrupted audio file: {save_file_path}")
            except:
                pass
        
        logger.error(f"Error generating audio for folder {folder}: {e}")
        raise Exception(f"Failed to generate audio: {str(e)}") from e


# text_to_speech_file("Hey I am a good boy and its the python course", "ac9a7034-2bf9-11f0-b9c0-ad551e1c593a")