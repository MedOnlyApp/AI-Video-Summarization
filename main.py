import os, base64
from moviepy import VideoFileClip
from groq import Groq
from pydub import AudioSegment

import subprocess
import threading as th
import numpy as np
from PIL import Image
import io
import json5

class Audio:
    def __init__(self, API_KEY):
        pass

    def extract_audio(self):
        video = VideoFileClip("004.Dumpster Diving - SY0-601 CompTIA Security+  - 1.1.mp4")
        video.audio.write_audiofile("audio.wav")
        
        return Audio().get_audio_size_duration(filename="audio.wav")
    
    def get_audio_size_duration(self, filename:str):

        filename = "audio.wav"
        size_bytes = os.path.getsize(filename)
        size_mb = size_bytes / (1024 * 1024)

        print(f"File size: {size_bytes} bytes ({size_mb:.2f} MB)")

        audio = AudioSegment.from_wav("audio.wav")
        duration = len(audio) / 1000  # pydub returns milliseconds
        print(f"Duration: {duration:.2f} seconds")
        
        return (size_mb, duration)
    
    def audio_to_chunks(self, size:float, duration:float):

        # Load audio
        audio = AudioSegment.from_wav("audio.wav")

        # Create output folder
        os.makedirs("chunks", exist_ok=True)

        # Split length in milliseconds
        chunk_length_ms = int((duration/(int(size/19)+1)) * 1000)  # *1000 to turn to seconds

        for i, start in enumerate(range(0, len(audio), chunk_length_ms)):
            end = start + chunk_length_ms
            chunk = audio[start:end]
            chunk.export(f"chunks/chunk_{i:03d}.wav", format="wav")

        print("Audio split complete!")
        return
    
    def speech_to_text(self, filename:str):

        filename = "audio.wav"

        (size, duration) = self.get_audio_size_duration(filename=filename)

        if duration > 72000: # ! if the audio is longer 72k seconds (limit) 
            return "too long"
        
        transcribed_text = ""

        if size > 19:
            self.audio_to_chunks(size=size, duration=duration)

            for i in range(len(os.listdir("chunks"))):
                with open(f"chunks/chunk_{i:03d}.wav", "rb") as file:
                    transcription = self.client.audio.transcriptions.create(
                    file=(filename, file.read()),
                    model="whisper-large-v3",
                    temperature=0,
                    response_format="verbose_json",
                    )
                    # print(transcription.text)
                    transcribed_text = transcribed_text + " " + transcription.text

        else:
            with open(filename, "rb") as file:
                transcription = self.client.audio.transcriptions.create(
                file=(filename, file.read()),
                model="whisper-large-v3",
                temperature=0,
                response_format="verbose_json",
                )
                # print(transcription.text)
            transcribed_text = transcription.text

        # print('size : ', size, " -- duration : ", duration)

        return transcribed_text
    

class Video:
    def __init__(self, API_KEY):
        self.base64_img = []
        self.frames_description = ""
        pass

    def update_frames_description(self):
        self.frames_description += self.describe_frames(frames=self.base64_img) + "\n"
        return

    def extract_frames(self, filename:str, fps:str):

        filename = "004.Dumpster Diving - SY0-601 CompTIA Security+  - 1.1.mp4"

        width = 1280
        height = 720

        command = [
            r"ffmpeg-2026-02-26-git-6695528af6-essentials_build\bin\ffmpeg.exe",
            "-i", filename,
            "-vf", "fps=1/5,scale=1280:-1",
            "-f", "image2pipe",
            "-pix_fmt", "rgb24",
            "-vcodec", "rawvideo",
            "-"
        ]

        pipe = subprocess.Popen(command, stdout=subprocess.PIPE, bufsize=10**8)

        frame_size = width * height * 3

        # frames_description = ""
        i = 1
        while True:
            raw_frame = pipe.stdout.read(frame_size)
            if not raw_frame:
                break

            frame = np.frombuffer(raw_frame, np.uint8).reshape((height, width, 3))

            # > Process frame here
            t = th.Thread(target=lambda : self.base64_img.append(self.convert_to_base64(frame=frame)))
            t.start()

            # > Describe the frames with meta-llama/llama-4-scout-17b-16e-instruct model
            if i % 5 == 0:
                self.frames_description += f"Frame {i-5+1} to {i}:\n"
                th.Thread(target=self.update_frames_description)
                self.base64_img.clear()

            print('le i est : ', i)
            i = i+1

        # print(frames_description)
        return 

    def convert_to_base64(self, frame):

        # Convert to PIL Image
        img = Image.fromarray(frame)

        # Convert to bytes
        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        image_bytes = buf.getvalue()

        # Convert to base64 for Groq API
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        return image_base64

    def describe_frames(self, frames):

        content = [{
                    "type": "text",
                    "text": """Describe the images in a 20 word sentence maximum. "
                            Return the sentence only as JSON labeled 'phrase'."""
                }]

        for i in range(len(frames)):
            IMAGE_DATA_URL = f"data:image/jpeg;base64,{frames[i]}"
            content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": IMAGE_DATA_URL
                    }
                    })


        completion = self.client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[
                {
                    "role": "user",
                    "content": content
                }
            ],
            response_format={"type": "json_object"},
            temperature=0,
            stream=False,
        )

        response = completion.choices[0].message.content
        response_dict = json5.loads(response)

        return response_dict["phrase"]



class chatbot(Audio, Video):
    def __init__(self, API_KEY):
        self.client = Groq(api_key=API_KEY)
        Audio.__init__(self, API_KEY=API_KEY)
        Video.__init__(self, API_KEY=API_KEY)


        
        # print(self.audio_transcribed)
        pass

    def run_transcription(self):
        self.audio_transcribed = self.speech_to_text("")
        return

    def get_summury(self):

        t = th.Thread(target=self.run_transcription)
        t.start()

        self.extract_frames("", fps="")

        completion = self.client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
            {
                "role": "system",
                "content": """You are AI assistant that summurizes videos and returns a JSON with the summurization labeled 'text'.
                            you will be given two things :
                            1- The transcribed audio of the video.
                            2- The description of the frames
                            """
            },
            {
                "role": "user",
                "content": f"""transcribed audio : {self.audio_transcribed}
                            description of the frames : {self.frames_description}
                            """
            }
            ],
            temperature=1,
            max_completion_tokens=8192,
            top_p=1,
            reasoning_effort="medium",
            stream=True,
            stop=None
        )

        for chunk in completion:
            print(chunk.choices[0].delta.content or "", end="")
        return


# obj = Audio()
# # (size, duration) = obj.get_audio_size_duration(filename="")
# # obj.audio_to_chunks(size=size, duration=duration)
# text = obj.speech_to_text("")

# print(text)


object = chatbot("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")
object.get_summury()
# create thread
# t = th.Thread(target=object.extract_frames(filename="", fps=""))

# start thread
# t.start()

# wait for thread to finish
# t.join()

print("Main program finished")

# object.extract_frames(filename="", fps="")

# print(len(object.base64_img))